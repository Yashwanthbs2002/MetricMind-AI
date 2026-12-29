"""Read the source tables from another database, in place of downloaded files.

The tables are first copied to CSV files. After that, the same loader, rules and load history
apply, so there is only one way into the database.
"""

import csv
from pathlib import Path

from sqlalchemy import Engine, MetaData, Table, inspect, select

from metricmind.ingestion.sources import SOURCES

ROWS_PER_FETCH = 10_000


def export_tables(source_engine: Engine, folder: Path) -> None:
    """Write one CSV file per source table. A table has the name of its file, without .csv."""
    names = {Path(source.file_name).stem for source in SOURCES}
    missing = names - set(inspect(source_engine).get_table_names())
    if missing:
        raise ValueError(f"The source database has no table: {', '.join(sorted(missing))}")

    for name in sorted(names):
        table = Table(name, MetaData(), autoload_with=source_engine)
        with (
            source_engine.connect() as connection,
            open(folder / f"{name}.csv", "w", encoding="utf-8", newline="") as file,
        ):
            rows = connection.execution_options(yield_per=ROWS_PER_FETCH).execute(select(table))
            writer = csv.writer(file)
            writer.writerow(rows.keys())
            writer.writerows(rows)
