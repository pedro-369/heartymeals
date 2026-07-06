"""Application paths and configuration."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
APP_NAME = "HeartyFlow"
BUSINESS_NAME = "Hearty Meals"

DB_DIR = BASE_DIR / "database"
DB_PATH = DB_DIR / "heartyflow.db"
SCHEMA_PATH = DB_DIR / "schema.sql"

DATA_DIR = BASE_DIR / "data"
IMPORTS_DIR = DATA_DIR / "imports"
EXPORTS_DIR = DATA_DIR / "exports"

FICHAS_DIR = BASE_DIR / "FICHAS TECNICAS"
DEFAULT_FICHAS_FILE = FICHAS_DIR / "Fichas Técnicas.xlsx"
LOGO_DIR = BASE_DIR / "LOGO"
LOGO_PATH = LOGO_DIR / "hearty meals LOGO.jpg"

REPORTS_DIR = BASE_DIR / "reports"
MARKETING_DIR = BASE_DIR / "marketing"

DEFAULT_LOCALE = "en"
SUPPORTED_LOCALES = ("en", "pt")

__all__ = [
    "APP_NAME",
    "BASE_DIR",
    "BUSINESS_NAME",
    "DATA_DIR",
    "DB_DIR",
    "DB_PATH",
    "DEFAULT_FICHAS_FILE",
    "DEFAULT_LOCALE",
    "EXPORTS_DIR",
    "FICHAS_DIR",
    "IMPORTS_DIR",
    "LOGO_DIR",
    "LOGO_PATH",
    "MARKETING_DIR",
    "REPORTS_DIR",
    "SCHEMA_PATH",
    "SUPPORTED_LOCALES",
]