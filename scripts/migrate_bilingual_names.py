"""Populate name (EN) and name_pt (PT) for recipes and ingredients."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from database.connection import get_connection, init_db
from locales.food_names import to_english


def migrate() -> None:
    init_db()
    with get_connection() as conn:
        recipes = conn.execute("SELECT id, name, name_pt FROM recipes").fetchall()
        for row in recipes:
            source = row["name_pt"] or row["name"]
            en = to_english(source) or row["name"]
            pt = row["name_pt"] or row["name"]
            conn.execute(
                "UPDATE recipes SET name = ?, name_pt = ? WHERE id = ?",
                (en, pt, row["id"]),
            )

        ingredients = conn.execute("SELECT id, name, name_pt FROM ingredients").fetchall()
        for row in ingredients:
            source = row["name_pt"] or row["name"]
            en = to_english(source) or row["name"]
            pt = row["name_pt"] or row["name"]
            conn.execute(
                "UPDATE ingredients SET name = ?, name_pt = ? WHERE id = ?",
                (en, pt, row["id"]),
            )

        conn.commit()

    print(f"Migrated {len(recipes)} recipes and {len(ingredients)} ingredients.")


if __name__ == "__main__":
    migrate()