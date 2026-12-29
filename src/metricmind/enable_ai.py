"""Switch on the AI features. It asks for two secrets and writes the settings to .env.

It asks for the Gemini API key and for the password of the PostgreSQL administrator. The
administrator's password is used once and is not saved. The other two secrets are made at random.

Run: python -m metricmind.enable_ai
"""

import re
import secrets
from getpass import getpass
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

from metricmind.config import PROJECT_ROOT, get_settings
from metricmind.database.connection import build_url
from metricmind.database.create_reader import create_reader

ENV_FILE = PROJECT_ROOT / ".env"


def save_settings(file: Path, values: dict[str, str]) -> None:
    """Replace or add settings, and keep every other line of the file."""
    lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    for name, value in values.items():
        lines = [line for line in lines if not re.match(rf"\s*{name}\s*=", line)]
        lines.append(f"{name}={value}")
    file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    settings = get_settings()
    print("Nothing appears while you type or paste a secret. That is normal.")
    saved_key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    hint = " (press Enter to keep the one in .env)" if saved_key else ""
    gemini_key = getpass(f"Gemini API key{hint}: ").strip() or saved_key
    if not gemini_key:
        raise SystemExit("STOPPED: no key was entered. Nothing was changed.")
    admin_password = getpass("Password of the PostgreSQL user postgres: ")

    reader_password, access_key = secrets.token_urlsafe(24), secrets.token_urlsafe(12)
    admin = create_engine(build_url(settings).set(username="postgres", password=admin_password))
    try:
        create_reader(admin, settings.db_reader_user, reader_password)
    except OperationalError as error:
        raise SystemExit(
            "STOPPED: PostgreSQL refused the connection. Check the password of the user "
            "postgres. Nothing was changed."
        ) from error
    finally:
        admin.dispose()

    save_settings(
        ENV_FILE,
        {
            "GEMINI_API_KEY": gemini_key,
            "DB_READER_PASSWORD": reader_password,
            "APP_ACCESS_KEY": access_key,
        },
    )
    print("The AI features are on. Restart the application.")
    print(f"Type this access key into the sidebar of the dashboard: {access_key}")


if __name__ == "__main__":
    main()
