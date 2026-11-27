"""Shared database connection settings (used by Part 2 and the web app)."""
import os
from pathlib import Path

from sqlalchemy import create_engine

BASE_DIR = Path(__file__).resolve().parent
SQL_DIR = BASE_DIR / "sql"

DEFAULT_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/confdb"


def database_url() -> str:
    """Read DATABASE_URL and normalise it to the psycopg2 SQLAlchemy dialect.

    Hosting providers (Render, Railway, Heroku) give URLs that start with
    postgres:// or postgresql://; SQLAlchemy needs postgresql+psycopg2://.
    """
    url = os.environ.get("DATABASE_URL", DEFAULT_URL)
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def get_engine():
    return create_engine(database_url(), pool_pre_ping=True)


def read_sql(name: str) -> str:
    return (SQL_DIR / name).read_text(encoding="utf-8")


def run_script(conn, sql: str) -> None:
    """Execute a multi-statement SQL script as-is (no parameter interpolation)."""
    conn.exec_driver_sql(sql, execution_options={"no_parameters": True})


def reset_database(engine) -> None:
    """Drop and recreate all tables, load the seed data and create the view.

    This restores the initial dataset. Runs in one transaction.
    """
    with engine.begin() as conn:
        run_script(conn, read_sql("schema.sql"))
        run_script(conn, read_sql("seed.sql"))
        run_script(conn, read_sql("view.sql"))
