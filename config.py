"""
AgriTrace — application configuration.

All settings come from environment variables (see .env.example).
Nothing secret is hard-coded here. If a variable is missing, a safe
development default is used so the Phase 1 app still starts.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load variables from a local .env file if one exists (ignored if absent).
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration shared by every environment."""

    # Flask
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    FLASK_ENV = os.environ.get("FLASK_ENV", "development")

    # PostgreSQL — read here, used by database/db.py.
    # Phase 1 does not require the database to be running.
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "5432"))
    DB_NAME = os.environ.get("DB_NAME", "agritrace")
    DB_USER = os.environ.get("DB_USER", "postgres")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")

    # Keep Flask's own debug flag separate from our env name.
    DEBUG = FLASK_ENV == "development"
