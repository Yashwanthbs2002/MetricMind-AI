import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from metricmind.config import Settings, get_settings
from metricmind.database.connection import build_url, get_engine

needs_database = pytest.mark.skipif(
    get_settings().db_password is None,
    reason="DB_PASSWORD is not set",
)

INSERT_CUSTOMER = text(
    """
    INSERT INTO core.customers
        (customer_id, customer_unique_id, zip_code_prefix, city, state)
    VALUES
        ('test-customer', 'test-person', :zip_code, 'sao paulo', 'SP')
    """
)


@pytest.fixture
def connection():
    with get_engine().connect() as connection:
        yield connection
        connection.rollback()


def test_missing_password_gives_a_clear_error():
    settings = Settings(_env_file=None, db_password=None)

    with pytest.raises(ValueError, match="DB_PASSWORD"):
        build_url(settings)


def test_password_is_hidden_in_the_printed_url():
    settings = Settings(_env_file=None, db_password="not-a-real-password")

    assert "not-a-real-password" not in str(build_url(settings))


@needs_database
def test_valid_customer_is_accepted(connection):
    result = connection.execute(INSERT_CUSTOMER, {"zip_code": "09790"})

    assert result.rowcount == 1


@needs_database
def test_postal_code_without_its_zero_is_refused(connection):
    with pytest.raises(IntegrityError, match="zip_code_prefix"):
        connection.execute(INSERT_CUSTOMER, {"zip_code": "9790"})


@needs_database
def test_order_without_a_customer_is_refused(connection):
    insert_order = text(
        """
        INSERT INTO core.orders
            (order_id, customer_id, status, purchased_at, estimated_delivery_at)
        VALUES
            ('test-order', 'nobody', 'created', '2018-01-01', '2018-01-10')
        """
    )

    with pytest.raises(IntegrityError, match="customer_id"):
        connection.execute(insert_order)