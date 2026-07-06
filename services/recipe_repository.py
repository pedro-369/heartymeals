"""CRUD operations for recipes and recipe ingredients."""

from datetime import datetime
from typing import Any

import pandas as pd

from database.connection import get_connection, init_db
from services.recipe_costing import CostingResult, calculate_recipe_cost


def ensure_db() -> None:
    init_db()


def list_recipes() -> pd.DataFrame:
    with get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT
                id, name, name_pt, category, yield_grams, portion_size_g,
                calories_per_portion, yield_portions, suggested_sell_price,
                cached_total_cost, cached_cost_per_portion
            FROM recipes
            WHERE is_active = 1
            ORDER BY name
            """,
            conn,
        )
    if not df.empty:
        if "name_pt" not in df.columns:
            df["name_pt"] = df["name"].fillna("").astype(str)
        else:
            df["name_pt"] = df["name_pt"].fillna("").astype(str)
    return df


def get_recipe(recipe_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM recipes WHERE id = ? AND is_active = 1",
            (recipe_id,),
        ).fetchone()
        return dict(row) if row else None


def get_recipe_ingredients(recipe_id: int) -> pd.DataFrame:
    with get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT
                ri.id,
                ri.ingredient_id,
                i.name AS ingredient_name,
                i.name_pt AS ingredient_name_pt,
                ri.quantity,
                ri.unit,
                COALESCE(ri.cost_override, 0) AS unit_cost,
                ri.sort_order
            FROM recipe_ingredients ri
            JOIN ingredients i ON i.id = ri.ingredient_id
            WHERE ri.recipe_id = ?
            ORDER BY ri.sort_order, ri.id
            """,
            conn,
            params=(recipe_id,),
        )
    if not df.empty:
        if "ingredient_name_pt" not in df.columns:
            df["ingredient_name_pt"] = ""
        else:
            df["ingredient_name_pt"] = df["ingredient_name_pt"].fillna("").astype(str)
    return df


def create_recipe(
    name: str,
    category: str,
    yield_grams: float | None,
    portion_size_g: float | None,
    suggested_sell_price: float | None,
    notes: str | None = None,
    calories_per_portion: float | None = None,
) -> int:
    portions = (
        yield_grams / portion_size_g
        if yield_grams and portion_size_g and portion_size_g > 0
        else 1.0
    )
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO recipes (
                name, category, yield_grams, portion_size_g,
                calories_per_portion, yield_portions, suggested_sell_price, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name.strip(),
                category,
                yield_grams,
                portion_size_g,
                calories_per_portion,
                portions,
                suggested_sell_price,
                notes,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def update_selling_price(recipe_id: int, sell_price: float) -> None:
    """Update only the suggested sell price for a recipe."""
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipes SET
                suggested_sell_price = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (sell_price, recipe_id),
        )
        conn.commit()
    refresh_recipe_cost_cache(recipe_id)


def update_recipe(
    recipe_id: int,
    name: str,
    category: str,
    yield_grams: float | None,
    portion_size_g: float | None,
    suggested_sell_price: float | None,
    notes: str | None = None,
    calories_per_portion: float | None = None,
) -> None:
    portions = (
        yield_grams / portion_size_g
        if yield_grams and portion_size_g and portion_size_g > 0
        else 1.0
    )
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipes SET
                name = ?, category = ?, yield_grams = ?, portion_size_g = ?,
                calories_per_portion = ?, yield_portions = ?, suggested_sell_price = ?,
                notes = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                name.strip(),
                category,
                yield_grams,
                portion_size_g,
                calories_per_portion,
                portions,
                suggested_sell_price,
                notes,
                recipe_id,
            ),
        )
        conn.commit()


def delete_recipe(recipe_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE recipes SET is_active = 0, updated_at = datetime('now') WHERE id = ?",
            (recipe_id,),
        )
        conn.commit()


def _get_or_create_ingredient(
    conn,
    name: str,
    unit: str,
    unit_cost: float,
) -> int:
    import re

    name = name.strip()
    if not name or re.match(r"^[\d.]+$", name):
        raise ValueError(f"Invalid ingredient name: {name!r}")

    if unit == "each":
        cost_per_purchase = round(unit_cost, 4)
    elif unit == "g":
        cost_per_purchase = round(unit_cost * 1000, 4)
    elif unit == "ml":
        cost_per_purchase = round(unit_cost * 1000, 4)
    else:
        cost_per_purchase = round(unit_cost, 4)

    row = conn.execute(
        "SELECT id FROM ingredients WHERE LOWER(name) = LOWER(?) AND is_active = 1",
        (name,),
    ).fetchone()
    if row:
        conn.execute(
            """
            UPDATE ingredients SET
                default_unit = ?, purchase_unit = ?, cost_per_purchase = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (unit, unit, cost_per_purchase, row["id"]),
        )
        return int(row["id"])

    cur = conn.execute(
        """
        INSERT INTO ingredients (name, default_unit, purchase_unit, cost_per_purchase)
        VALUES (?, ?, ?, ?)
        """,
        (name, unit, unit, cost_per_purchase),
    )
    return int(cur.lastrowid)


def add_recipe_ingredient(
    recipe_id: int,
    ingredient_name: str,
    quantity: float,
    unit: str,
    unit_cost: float,
) -> None:
    with get_connection() as conn:
        ingredient_id = _get_or_create_ingredient(conn, ingredient_name, unit, unit_cost)
        existing = conn.execute(
            """
            SELECT id FROM recipe_ingredients
            WHERE recipe_id = ? AND ingredient_id = ?
            """,
            (recipe_id, ingredient_id),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE recipe_ingredients SET
                    quantity = ?, unit = ?, cost_override = ?
                WHERE id = ?
                """,
                (quantity, unit, unit_cost, existing["id"]),
            )
        else:
            max_order = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) FROM recipe_ingredients WHERE recipe_id = ?",
                (recipe_id,),
            ).fetchone()[0]
            conn.execute(
                """
                INSERT INTO recipe_ingredients (
                    recipe_id, ingredient_id, quantity, unit, cost_override, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (recipe_id, ingredient_id, quantity, unit, unit_cost, max_order + 1),
            )
        conn.commit()
    refresh_recipe_cost_cache(recipe_id)


def update_recipe_ingredient(
    line_id: int,
    quantity: float,
    unit: str,
    unit_cost: float,
) -> None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT recipe_id FROM recipe_ingredients WHERE id = ?",
            (line_id,),
        ).fetchone()
        conn.execute(
            """
            UPDATE recipe_ingredients SET
                quantity = ?, unit = ?, cost_override = ?
            WHERE id = ?
            """,
            (quantity, unit, unit_cost, line_id),
        )
        conn.commit()
        recipe_id = int(row["recipe_id"]) if row else None

    if recipe_id:
        refresh_recipe_cost_cache(recipe_id)


def delete_recipe_ingredient(line_id: int) -> None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT recipe_id FROM recipe_ingredients WHERE id = ?",
            (line_id,),
        ).fetchone()
        conn.execute("DELETE FROM recipe_ingredients WHERE id = ?", (line_id,))
        conn.commit()
        recipe_id = int(row["recipe_id"]) if row else None

    if recipe_id:
        refresh_recipe_cost_cache(recipe_id)


def replace_recipe_ingredients(recipe_id: int, ingredients_df: pd.DataFrame) -> None:
    """Replace all ingredient lines (used after scaling)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        for idx, row in ingredients_df.iterrows():
            ingredient_id = _get_or_create_ingredient(
                conn,
                str(row["ingredient_name"]),
                str(row["unit"]),
                float(row["unit_cost"]),
            )
            conn.execute(
                """
                INSERT INTO recipe_ingredients (
                    recipe_id, ingredient_id, quantity, unit, cost_override, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    recipe_id,
                    ingredient_id,
                    float(row["quantity"]),
                    str(row["unit"]),
                    float(row["unit_cost"]),
                    int(idx) + 1,
                ),
            )
        conn.commit()
    refresh_recipe_cost_cache(recipe_id)


def refresh_recipe_cost_cache(recipe_id: int) -> CostingResult:
    """Recalculate and persist cached cost fields on the recipe."""
    recipe = get_recipe(recipe_id)
    if not recipe:
        raise ValueError(f"Recipe {recipe_id} not found")

    ingredients = get_recipe_ingredients(recipe_id)
    costing = calculate_recipe_cost(
        ingredients,
        recipe.get("yield_grams"),
        recipe.get("portion_size_g"),
        recipe.get("yield_portions") or 1.0,
        recipe.get("suggested_sell_price"),
    )

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE recipes SET
                cached_ingredient_cost = ?,
                cached_total_cost = ?,
                cached_cost_per_portion = ?,
                calories_per_portion = ?,
                cost_updated_at = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                costing.total_food_cost,
                costing.total_food_cost,
                costing.cost_per_portion,
                costing.calories_per_portion,
                datetime.now().isoformat(timespec="seconds"),
                recipe_id,
            ),
        )
        conn.commit()

    return costing


def refresh_all_active_recipe_caches() -> int:
    """Recalculate cost and calories for every active recipe."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id FROM recipes WHERE is_active = 1 ORDER BY id"
        ).fetchall()
    for (recipe_id,) in rows:
        refresh_recipe_cost_cache(int(recipe_id))
    return len(rows)


def import_ingredients_from_dataframe(recipe_id: int, df: pd.DataFrame) -> int:
    """Import ingredient rows from Excel. Returns count of lines added/updated."""
    col_map = {
        "name": "ingredient_name",
        "ingredient": "ingredient_name",
        "ingredient_name": "ingredient_name",
        "qty": "quantity",
        "quantity": "quantity",
        "unit": "unit",
        "unit_cost": "unit_cost",
        "cost": "unit_cost",
        "cost_per_unit": "unit_cost",
    }
    normalized = df.copy()
    normalized.columns = [str(c).strip().lower() for c in normalized.columns]
    renamed = {}
    for col in normalized.columns:
        if col in col_map:
            renamed[col] = col_map[col]
    normalized = normalized.rename(columns=renamed)

    required = {"ingredient_name", "quantity", "unit", "unit_cost"}
    missing = required - set(normalized.columns)
    if missing:
        raise ValueError(
            f"Excel is missing columns: {', '.join(sorted(missing))}. "
            "Expected: Name, Quantity, Unit, Unit Cost"
        )

    count = 0
    for _, row in normalized.iterrows():
        name = str(row["ingredient_name"]).strip()
        if not name or name.lower() == "nan":
            continue
        add_recipe_ingredient(
            recipe_id,
            name,
            float(row["quantity"]),
            str(row["unit"]).strip(),
            float(row["unit_cost"]),
        )
        count += 1
    return count