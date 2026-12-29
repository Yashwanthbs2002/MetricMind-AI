"""Tests for the loader. They use the metricmind_test database, never the real one."""

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from metricmind.config import get_settings
from metricmind.ingestion.from_database import export_tables
from metricmind.ingestion.load_data import load_folder, load_source
from metricmind.ingestion.sample_data import write_sample_files
from metricmind.ingestion.sources import CUSTOMERS, ORDER_ITEMS, PRODUCTS

pytestmark = pytest.mark.skipif(
    get_settings().db_password is None,
    reason="DB_PASSWORD is not set",
)

CUSTOMER_HEADER = (
    "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
)


def write_customers(folder, rows):
    (folder / CUSTOMERS.file_name).write_text(CUSTOMER_HEADER + rows, encoding="utf-8")


def fetch(engine, sql):
    with engine.connect() as connection:
        return [tuple(row) for row in connection.execute(text(sql))]


def test_loading_twice_gives_the_same_rows(engine, tmp_path):
    write_customers(tmp_path, "c1,p1,09790,sao paulo,SP\nc2,p2,01151,curitiba,PR\n")

    first = load_source(engine, CUSTOMERS, tmp_path)
    second = load_source(engine, CUSTOMERS, tmp_path)

    assert first == second == (2, 2, 0)
    assert fetch(engine, "SELECT count(*) FROM core.customers") == [(2,)]
    assert fetch(engine, "SELECT count(*) FROM audit.load_runs") == [(2,)]


def test_changed_row_is_updated(engine, tmp_path):
    write_customers(tmp_path, "c1,p1,09790,sao paulo,SP\n")
    load_source(engine, CUSTOMERS, tmp_path)

    write_customers(tmp_path, "c1,p1,80010,curitiba,PR\n")
    load_source(engine, CUSTOMERS, tmp_path)

    assert fetch(engine, "SELECT zip_code_prefix, city FROM core.customers") == [
        ("80010", "curitiba")
    ]


def test_bad_rows_are_saved_with_every_reason(engine, tmp_path):
    write_customers(
        tmp_path,
        "c1,p1,09790,sao paulo,SP\n"
        "c2,p2,9790,sao paulo,Sao Paulo\n"
        "c1,p3,01151,curitiba,PR\n"
        "c4,p4,01151,,PR\n",
    )

    result = load_source(engine, CUSTOMERS, tmp_path)

    assert result == (4, 1, 3)
    assert fetch(engine, "SELECT line_number, reason FROM audit.rejected_rows ORDER BY 1") == [
        (3, "customer_zip_code_prefix has a wrong format; customer_state has a wrong format"),
        (4, "customer_id repeats an earlier line"),
        (5, "customer_city is missing"),
    ]


def test_item_for_an_unknown_order_is_rejected(engine, tmp_path):
    (tmp_path / ORDER_ITEMS.file_name).write_text(
        "order_id,order_item_id,product_id,seller_id,shipping_limit_date,price,freight_value\n"
        "nobody,1,p1,s1,2018-01-01 00:00:00,-5,abc\n",
        encoding="utf-8",
    )

    load_source(engine, ORDER_ITEMS, tmp_path)

    [(reason,)] = fetch(engine, "SELECT reason FROM audit.rejected_rows")
    assert "order_id does not exist in orders" in reason
    assert "price has a wrong format" in reason
    assert "freight_value has a wrong format" in reason


def test_category_without_a_translation_is_added(engine, tmp_path):
    (tmp_path / PRODUCTS.file_name).write_text(
        "product_id,product_category_name,product_name_lenght,product_description_lenght,"
        "product_photos_qty,product_weight_g,product_length_cm,product_height_cm,product_width_cm\n"
        "p1,pc_gamer,,,,,,,\n"
        "p2,,,,,,,,\n",
        encoding="utf-8",
    )

    assert load_source(engine, PRODUCTS, tmp_path) == (2, 2, 0)
    assert fetch(engine, "SELECT * FROM core.product_categories") == [("pc_gamer", None)]


def test_failed_load_changes_nothing_and_is_recorded(engine, tmp_path):
    write_customers(tmp_path, "c1,p1,09790,sao paulo,SP\n")
    load_source(engine, CUSTOMERS, tmp_path)

    renamed_header = CUSTOMER_HEADER.replace("customer_city", "town")
    (tmp_path / CUSTOMERS.file_name).write_text(
        renamed_header + "c9,p9,01151,curitiba,PR\n", encoding="utf-8"
    )
    with pytest.raises(Exception, match="column name mismatch"):
        load_source(engine, CUSTOMERS, tmp_path)

    assert fetch(engine, "SELECT customer_id FROM core.customers") == [("c1",)]
    assert fetch(engine, "SELECT status FROM audit.load_runs ORDER BY load_id") == [
        ("succeeded",),
        ("failed",),
    ]


def test_missing_file_is_named(engine, tmp_path):
    with pytest.raises(FileNotFoundError, match="olist_orders_dataset.csv"):
        load_folder(engine, tmp_path)


def test_tables_of_another_database_can_be_exported(tmp_path):
    """SQLite plays the other database, so the test needs no second server."""
    files, exported = tmp_path / "files", tmp_path / "exported"
    exported.mkdir()
    write_sample_files(files)
    source = create_engine(f"sqlite:///{tmp_path / 'source.db'}")
    for file in files.glob("*.csv"):
        pd.read_csv(file, dtype=str).to_sql(file.stem, source, index=False)

    export_tables(source, exported)
    source.dispose()

    for file in files.glob("*.csv"):
        copy = pd.read_csv(exported / file.name, dtype=str)
        pd.testing.assert_frame_equal(copy, pd.read_csv(file, dtype=str))
