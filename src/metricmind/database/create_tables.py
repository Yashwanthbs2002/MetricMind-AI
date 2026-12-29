"""Create the MetricMind AI tables from the SQL file."""

from sqlalchemy import Engine, inspect

from metricmind.config import PROJECT_ROOT
from metricmind.database.connection import get_engine

SCHEMA_FILE = PROJECT_ROOT / "sql" / "001_create_tables.sql"


def create_tables(engine: Engine) -> bool:
    """Create all tables. Return False if they already exist."""
    if inspect(engine).has_schema("core"):
        return False

    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with engine.begin() as connection:
        connection.exec_driver_sql(sql)
    return True


def main() -> None:
    engine = get_engine()
    created = create_tables(engine)
    print("Tables created." if created else "Tables already exist. Nothing changed.")

    inspector = inspect(engine)
    for schema in ("core", "audit"):
        for table in sorted(inspector.get_table_names(schema=schema)):
            print(f"  {schema}.{table}")


if __name__ == "__main__":
    main()