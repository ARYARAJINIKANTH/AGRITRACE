"""
AgriTrace — database connection + query helpers.

Phase 1 prepared the connection; Phase 2 adds small query helpers so
routes don't repeat connection boilerplate.

Design rules:
- Credentials come from environment variables (config.py), never hard-coded.
- Every query uses psycopg's %s placeholders (parameterised) — this is
  what protects the app from SQL injection. Never build SQL with
  f-strings using user input.
- Connection failures raise DatabaseUnavailable instead of crashing.
"""

import psycopg
from psycopg import OperationalError
from psycopg.rows import dict_row

from config import Config


class DatabaseUnavailable(Exception):
    """Raised when PostgreSQL cannot be reached."""


def get_connection():
    """
    Open a new PostgreSQL connection using psycopg.

    Returns a psycopg connection object. The caller is responsible for
    closing it (use a `with` statement). Raises DatabaseUnavailable
    with a beginner-friendly message if the database is unreachable.
    """
    try:
        return psycopg.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            dbname=Config.DB_NAME,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            connect_timeout=5,  # fail fast instead of hanging the page
        )
    except OperationalError as exc:
        raise DatabaseUnavailable(
            "Could not connect to PostgreSQL. Check that the server is "
            "running and that DB_HOST / DB_PORT / DB_NAME / DB_USER / "
            "DB_PASSWORD in your .env file are correct."
        ) from exc


# ── Query helpers (Phase 2) ─────────────────────────────────────────────────
# Each helper opens a connection, runs one statement, and closes it.
# Rows come back as plain dicts (dict_row) — easy to use in templates.

def fetch_all(sql, params=()):
    """Run a SELECT and return a list of dicts (empty list if no rows)."""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def fetch_one(sql, params=()):
    """Run a SELECT and return the first row as a dict, or None."""
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def execute(sql, params=()):
    """
    Run an INSERT / UPDATE / DELETE and commit.
    Returns the number of affected rows.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            affected = cur.rowcount
        conn.commit()
    return affected


def execute_returning(sql, params=()):
    """
    Run an INSERT ... RETURNING and commit.
    Returns the returned row as a dict (e.g. the new user_id).
    """
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
        conn.commit()
    return row


def check_database():
    """
    Lightweight health check used by the /health endpoint.

    Returns a dict like {"status": "connected"} or
    {"status": "unavailable", "detail": "..."}. Never raises, so the
    health endpoint can always answer.
    """
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        return {"status": "connected"}
    except DatabaseUnavailable as exc:
        return {"status": "unavailable", "detail": str(exc)}
    except Exception as exc:  # pragma: no cover - defensive fallback
        return {"status": "unavailable", "detail": f"Unexpected error: {exc}"}
