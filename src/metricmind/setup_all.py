"""Prepare a new database in one step: tables, data, metrics, reader. Safe to run again.

The real Olist files are used when they are in data/raw. Without them, invented sample data is
loaded into an empty database, so that the application can be tried.

Run: python -m metricmind.setup_all
"""

from sqlalchemy import text

from metricmind.config import get_settings
from metricmind.database.connection import get_engine
from metricmind.database.create_reader import create_reader, may_create_accounts
from metricmind.database.create_tables import create_tables
from metricmind.ingestion.load_data import RAW_DATA, load_folder
from metricmind.ingestion.sample_data import SAMPLE_FOLDER, write_sample_files
from metricmind.ingestion.sources import SOURCES
from metricmind.metrics.refresh import refresh_metrics


def main() -> None:
    engine = get_engine()
    create_tables(engine)
    with engine.connect() as connection:
        has_orders = connection.execute(
            text("SELECT EXISTS (SELECT 1 FROM core.orders)")
        ).scalar_one()

    if has_orders:
        print("Orders are already loaded.")
    elif all((RAW_DATA / source.file_name).exists() for source in SOURCES):
        print(f"Loading the files in {RAW_DATA}")
        load_folder(engine, RAW_DATA)
    else:
        print("The Olist files are not in data/raw. Loading INVENTED sample data.")
        write_sample_files(SAMPLE_FOLDER)
        load_folder(engine, SAMPLE_FOLDER)

    with engine.begin() as connection:
        connection.execute(text("ANALYZE"))
        counts = refresh_metrics(connection)
    print(f"Stored {counts['metric_history']:,} metric values, {counts['anomalies']} anomalies.")

    # In Docker the application's account may create others. Elsewhere, use enable_ai.
    settings = get_settings()
    if settings.db_reader_password and may_create_accounts(engine):
        create_reader(
            engine, settings.db_reader_user, settings.db_reader_password.get_secret_value()
        )
        print("The read-only account is ready.")


if __name__ == "__main__":
    main()
