"""One-time cleanup: junk ingredient names and inflated costs."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.connection import get_connection, init_db
from services.inventory_service import (
    cleanup_junk_ingredients,
    ensure_db,
    fix_ingredient_costs,
    fix_outlier_recipe_costs,
    fix_packaging_units,
    is_junk_ingredient_name,
)

MAX_REASONABLE_COST = 250.0


def main() -> None:
    ensure_db()
    junk = cleanup_junk_ingredients()
    outliers = fix_outlier_recipe_costs()
    packaging = fix_packaging_units()
    costs = fix_ingredient_costs()
    print(f"Deactivated junk ingredients: {junk}")
    print(f"Fixed outlier recipe costs: {outliers}")
    print(f"Fixed packaging units: {packaging}")
    print(f"Fixed ingredient costs: {costs}")

    with get_connection() as conn:
        active = conn.execute(
            "SELECT COUNT(*) AS n FROM ingredients WHERE is_active = 1"
        ).fetchone()["n"]
        bad = conn.execute(
            "SELECT COUNT(*) AS n FROM ingredients WHERE is_active = 1"
        ).fetchall()
        names = conn.execute(
            "SELECT name FROM ingredients WHERE is_active = 1"
        ).fetchall()
        junk_left = sum(1 for r in names if is_junk_ingredient_name(r["name"]))
        high = conn.execute(
            "SELECT COUNT(*) AS n FROM ingredients WHERE is_active = 1 AND cost_per_purchase > ?",
            (MAX_REASONABLE_COST,),
        ).fetchone()["n"]
    print(f"Active ingredients: {active}, junk names left: {junk_left}, high costs left: {high}")


if __name__ == "__main__":
    main()