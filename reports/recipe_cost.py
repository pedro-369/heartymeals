"""Recipe costing report builders."""

import pandas as pd

from database.connection import query_df


def build_recipe_cost_report() -> pd.DataFrame:
    """Return a summary of recipes with line counts (costing logic added in Phase 1)."""
    sql = """
        SELECT
            r.id,
            r.name,
            r.name_pt,
            r.yield_portions,
            r.packaging_cost,
            r.labour_cost,
            r.overhead_cost,
            r.cached_cost_per_portion,
            r.target_food_cost_pct,
            COUNT(rl.id) AS ingredient_count
        FROM recipes r
        LEFT JOIN recipe_ingredients rl ON rl.recipe_id = r.id
        WHERE r.is_active = 1
        GROUP BY r.id
        ORDER BY r.name
    """
    return query_df(sql)