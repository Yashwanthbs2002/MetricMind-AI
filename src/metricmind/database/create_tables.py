"""Create the MetricMind AI tables from the SQL files."""

from sqlalchemy import Engine, inspect

from metricmind.config import PROJECT_ROOT
from metricmind.database.connection import get_engine

SQL_FOLDER = PROJECT_ROOT / "sql"

# Each file creates the schema named on the left, so an existing schema means it already ran.
SCHEMA_FILES = {
    "core": "001_create_tables.sql",
    "staging": "002_create_staging.sql",
    "analytics": "003_create_analytics.sql",
}


def create_tables(engine: Engine) -> list[str]:
    """Run each SQL file that has not run yet. Return the names of those files."""
    existing = inspect(engine).get_schema_names()
    new_files = [file for schema, file in SCHEMA_FILES.items() if schema not in existing]

    with engine.begin() as connection:
        for file in new_files:
            connection.exec_driver_sql((SQL_FOLDER / file).read_text(encoding="utf-8"))
    return new_files


def main() -> None:
    engine = get_engine()
    new_files = create_tables(engine)
    for file in new_files:
        print(f"Ran {file}")
    if not new_files:
        print("Tables already exist. Nothing changed.")

    inspector = inspect(engine)
    for schema in ("core", "audit", "staging", "analytics"):
        print(f"{schema}: {len(inspector.get_table_names(schema=schema))} tables")


if __name__ == "__main__":
    main()
