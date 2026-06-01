import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _get_csv_env(name, default=""):
    raw_value = os.environ.get(name, default)
    return [item.strip() for item in raw_value.split(",") if item.strip()]


def _load_env_file():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value and len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ.setdefault(key, value)


_load_env_file()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "atfep-dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'atfep.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SUPERUSER_COMPANY_ID = os.environ.get("SUPERUSER_COMPANY_ID", "SUPER001")
    BOOTSTRAP_ADMIN_IDS = _get_csv_env(
        "BOOTSTRAP_ADMIN_IDS", "31103,31104,31105,31106,31107,31108,31109,31110,31111,31112"
    )

    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_RECIPIENT = os.environ.get("MAIL_RECIPIENT", "")
    SUPPORT_EMAIL = os.environ.get("SUPPORT_EMAIL") or MAIL_RECIPIENT or "support@atfep.local"
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-5")
    OPENAI_REASONING_EFFORT = os.environ.get("OPENAI_REASONING_EFFORT", "low")
