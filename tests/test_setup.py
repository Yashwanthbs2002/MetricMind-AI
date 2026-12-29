import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from metricmind.database.create_reader import create_reader, may_create_accounts
from metricmind.enable_ai import save_settings


def test_settings_are_replaced_and_others_are_kept(tmp_path):
    file = tmp_path / ".env"
    file.write_text("DB_PASSWORD=keep\nGEMINI_API_KEY=old\n", encoding="utf-8")

    save_settings(file, {"GEMINI_API_KEY": "new", "APP_ACCESS_KEY": "key"})

    assert file.read_text(encoding="utf-8").splitlines() == [
        "DB_PASSWORD=keep",
        "GEMINI_API_KEY=new",
        "APP_ACCESS_KEY=key",
    ]


def test_reader_can_read_but_not_write(sample_engine):
    if not may_create_accounts(sample_engine):
        pytest.skip("Only an administrator can create accounts. GitHub Actions runs this test.")
    create_reader(sample_engine, "metricmind_test_reader", "it's a secret")
    url = sample_engine.url.set(username="metricmind_test_reader", password="it's a secret")
    reader = create_engine(url)

    with reader.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM core.orders")).scalar_one() > 0
        with pytest.raises(DBAPIError, match="read-only transaction"):
            connection.execute(text("DELETE FROM core.order_items"))
    with reader.connect() as connection:
        connection.execute(text("SET TRANSACTION READ WRITE"))
        with pytest.raises(DBAPIError, match="permission denied"):
            connection.execute(text("DELETE FROM core.order_items"))

    reader.dispose()
    with sample_engine.begin() as connection:
        connection.execute(text("DROP OWNED BY metricmind_test_reader"))
        connection.execute(text("DROP ROLE metricmind_test_reader"))
