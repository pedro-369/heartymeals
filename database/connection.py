"""SQLite connection and initialization."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from database.migrations import run_migrations
from utils.config import DB_DIR, DB_PATH, SCHEMA_PATH


def init_db(db_path: Path | None = None) -> Path:
    """Create the database directory and apply schema if needed."""
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)

    with get_connection(path) as conn:
        schema = SCHEMA_PATH.read_text(encoding="utf-8")
        conn.executescript(schema)
        run_migrations(conn)
        conn.commit()

    return path


@contextmanager
def get_connection(db_path: Path | None = None) -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection with row factory enabled."""
    path = db_path or DB_PATH
    conn = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def query_df(sql: str, params: tuple | dict | None = None, db_path: Path | None = None):
    """Run a SELECT and return a pandas DataFrame."""
    import pandas as pd

    with get_connection(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params or {})