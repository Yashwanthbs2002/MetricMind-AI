"""Create the database account that can only read. The assistant uses it for everything."""

from psycopg import sql
from sqlalchemy import Engine, text

SCHEMAS = ("core", "analytics", "audit")


def create_reader(admin_engine: Engine, name: str, password: str) -> None:
    """Create the account, or give it the new password. Needs an administrator's connection."""
    role = sql.Identifier(name)
    schemas = sql.SQL(", ").join(map(sql.Identifier, SCHEMAS))
    statements = [
        # PostgreSQL does not accept parameters here, so psycopg quotes the values.
        sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(password)),
        sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(role),
        sql.SQL("ALTER ROLE {} SET statement_timeout = '5s'").format(role),
        sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schemas, role),
        sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(schemas, role),
    ]
    with admin_engine.begin() as connection:
        exists = connection.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :name)"), {"name": name}
        ).scalar_one()
        if not exists:
            statements.insert(0, sql.SQL("CREATE ROLE {}").format(role))
        with connection.connection.cursor() as cursor:
            for statement in statements:
                cursor.execute(statement)


def may_create_accounts(engine: Engine) -> bool:
    with engine.connect() as connection:
        return connection.execute(
            text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
        ).scalar_one()
