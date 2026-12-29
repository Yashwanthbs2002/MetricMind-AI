"""Load the Olist data into PostgreSQL. Safe to run again.

Run: python -m metricmind.ingestion.load_data
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple

from sqlalchemy import Connection, Engine, create_engine, inspect, text

from metricmind.config import PROJECT_ROOT, get_settings
from metricmind.database.connection import get_engine
from metricmind.ingestion.from_database import export_tables
from metricmind.ingestion.sources import SOURCES, Source

RAW_DATA = PROJECT_ROOT / "data" / "raw"
CHUNK_SIZE = 1024 * 1024


class LoadResult(NamedTuple):
    rows_read: int
    rows_loaded: int
    rows_rejected: int


def copy_to_staging(connection: Connection, source: Source, folder: Path) -> int:
    """Replace the staging rows with the rows of the CSV file. Return how many there are."""
    table = f"staging.{source.table}"
    columns = [
        column["name"]
        for column in inspect(connection).get_columns(source.table, schema="staging")
        if column["name"] not in ("line_number", "reject_reason")
    ]
    copy_sql = (
        f"COPY {table} ({', '.join(columns)}) FROM STDIN "
        f"WITH (FORMAT csv, HEADER match, FORCE_NULL ({', '.join(columns)}))"
    )

    connection.execute(text(f"TRUNCATE {table} RESTART IDENTITY"))
    with (
        open(folder / source.file_name, encoding="utf-8-sig") as file,
        connection.connection.cursor() as cursor,
        cursor.copy(copy_sql) as copy,
    ):
        while chunk := file.read(CHUNK_SIZE):
            copy.write(chunk)
    connection.execute(text(f"ANALYZE {table}"))

    return connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def reject_bad_rows(connection: Connection, source: Source, load_id: int) -> int:
    """Save every row that breaks a rule, with all its reasons. Return how many there are."""
    for rule in source.rules:
        connection.execute(
            text(
                f"UPDATE staging.{source.table} s "
                f"SET reject_reason = concat_ws('; ', s.reject_reason, CAST(:reason AS text)) "
                f"WHERE {rule.condition}"
            ),
            {"reason": rule.reason},
        )

    result = connection.execute(
        text(
            f"INSERT INTO audit.rejected_rows (load_id, line_number, reason, row_data) "
            f"SELECT :load_id, s.line_number, s.reject_reason, "
            f"       to_jsonb(s) - 'line_number' - 'reject_reason' "
            f"FROM staging.{source.table} s "
            f"WHERE s.reject_reason IS NOT NULL "
            f"ORDER BY s.line_number"
        ),
        {"load_id": load_id},
    )
    return result.rowcount


def add_new_categories(connection: Connection) -> None:
    """Add the categories that products use but the translation file does not list."""
    connection.execute(
        text(
            "INSERT INTO core.product_categories (category_name) "
            "SELECT DISTINCT product_category_name FROM staging.products "
            "WHERE reject_reason IS NULL AND product_category_name IS NOT NULL "
            "ON CONFLICT DO NOTHING"
        )
    )


def save_good_rows(connection: Connection, source: Source) -> int:
    """Insert new rows and update existing ones. Return how many were saved."""
    updates = [
        f"{column} = EXCLUDED.{column}" for column in source.columns if column not in source.key
    ]
    result = connection.execute(
        text(
            f"INSERT INTO core.{source.table} ({', '.join(source.columns)}) "
            f"SELECT {', '.join(source.columns.values())} "
            f"FROM staging.{source.table} WHERE reject_reason IS NULL "
            f"ON CONFLICT ({', '.join(source.key)}) DO UPDATE SET {', '.join(updates)}"
        )
    )
    return result.rowcount


def start_run(engine: Engine, source: Source) -> int:
    with engine.begin() as connection:
        return connection.execute(
            text(
                "INSERT INTO audit.load_runs (table_name, file_name) "
                "VALUES (:table, :file) RETURNING load_id"
            ),
            {"table": source.table, "file": source.file_name},
        ).scalar_one()


def finish_run(connection: Connection, load_id: int, result: LoadResult) -> None:
    connection.execute(
        text(
            "UPDATE audit.load_runs "
            "SET status = 'succeeded', finished_at = clock_timestamp(), rows_read = :rows_read, "
            "    rows_loaded = :rows_loaded, rows_rejected = :rows_rejected "
            "WHERE load_id = :load_id"
        ),
        {"load_id": load_id, **result._asdict()},
    )


def fail_run(engine: Engine, load_id: int, error: Exception) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE audit.load_runs "
                "SET status = 'failed', finished_at = clock_timestamp(), error_message = :message "
                "WHERE load_id = :load_id"
            ),
            {"load_id": load_id, "message": str(error)},
        )


def load_source(engine: Engine, source: Source, folder: Path) -> LoadResult:
    """Load one file. Either all of its good rows are saved, or nothing changes."""
    load_id = start_run(engine, source)
    try:
        with engine.begin() as connection:
            rows_read = copy_to_staging(connection, source, folder)
            rows_rejected = reject_bad_rows(connection, source, load_id)
            if source.table == "products":
                add_new_categories(connection)
            rows_loaded = save_good_rows(connection, source)

            result = LoadResult(rows_read, rows_loaded, rows_rejected)
            finish_run(connection, load_id, result)
    except Exception as error:
        fail_run(engine, load_id, error)
        raise
    return result


def load_folder(engine: Engine, folder: Path) -> dict[str, LoadResult]:
    """Load all seven files from a folder. Stop at the first file that fails."""
    missing_files = [s.file_name for s in SOURCES if not (folder / s.file_name).exists()]
    if missing_files:
        raise FileNotFoundError(f"Not found in {folder}: {', '.join(missing_files)}")
    return {source.table: load_source(engine, source, folder) for source in SOURCES}


def main() -> None:
    parser = argparse.ArgumentParser(description="Load the source data into PostgreSQL.")
    parser.add_argument("--folder", type=Path, default=RAW_DATA, help="where the CSV files are")
    parser.add_argument(
        "--from-database",
        action="store_true",
        help="read the tables from SOURCE_DATABASE_URL in place of files",
    )
    arguments = parser.parse_args()

    try:
        if arguments.from_database:
            url = get_settings().source_database_url
            if url is None:
                raise SystemExit("SOURCE_DATABASE_URL is not set. Add it to your .env file.")
            with TemporaryDirectory() as folder:
                export_tables(create_engine(url.get_secret_value()), Path(folder))
                results = load_folder(get_engine(), Path(folder))
        else:
            results = load_folder(get_engine(), arguments.folder)
    except FileNotFoundError as error:
        raise SystemExit(str(error)) from error

    print(f"{'table':<20}{'read':>9}{'loaded':>9}{'rejected':>10}")
    for table, result in results.items():
        print(
            f"{table:<20}{result.rows_read:>9,}{result.rows_loaded:>9,}{result.rows_rejected:>10,}"
        )


if __name__ == "__main__":
    main()
