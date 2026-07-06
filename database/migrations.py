"""Lightweight schema migrations for existing databases."""

import sqlite3

# Each migration is idempotent (safe to re-run).
MIGRATIONS: list[str] = [
    "ALTER TABLE recipes ADD COLUMN yield_grams REAL",
    "ALTER TABLE recipes ADD COLUMN suggested_sell_price REAL",
    "ALTER TABLE recipes ADD COLUMN calories_per_portion REAL",
    "ALTER TABLE orders ADD COLUMN needs_delivery INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE orders ADD COLUMN delivery_address TEXT",
    "ALTER TABLE orders ADD COLUMN delivery_fee REAL NOT NULL DEFAULT 0.0",
    "ALTER TABLE orders ADD COLUMN delivery_zone TEXT",
]


def run_migrations(conn: sqlite3.Connection) -> None:
    """Apply pending column migrations, ignoring duplicates."""
    for sql in MIGRATIONS:
        try:
            conn.execute(sql)
        except sqlite3.OperationalError as exc:
            if "duplicate column" not in str(exc).lower():
                raise
    conn.commit()