"""Recipe food-cost and margin calculations."""

from dataclasses import dataclass
from typing import Any

import pandas as pd

from services.nutrition import add_line_calories, calculate_recipe_calories

RECIPE_CATEGORIES = [
    "Protein",
    "Vegetarian",
    "Vegan",
    "Carb / Side",
    "Soup",
    "Sauce",
    "Breakfast",
    "Snack",
    "Other",
]

UNITS = ["g", "kg", "ml", "l", "each"]


@dataclass
class CostingResult:
    portions: float
    total_food_cost: float
    cost_per_portion: float
    food_cost_pct: float | None
    gross_margin_per_portion: float | None
    total_calories: float | None
    calories_per_portion: float | None
    calories_estimated: bool
    ingredient_lines: pd.DataFrame


def compute_portions(
    yield_grams: float | None,
    portion_size_g: float | None,
    yield_portions: float = 1.0,
) -> float:
    """Derive portion count from yield grams and portion size, with fallback."""
    if yield_grams and portion_size_g and portion_size_g > 0:
        return yield_grams / portion_size_g
    return max(yield_portions, 1.0)


def line_food_cost(quantity: float, unit_cost: float) -> float:
    """Cost for one ingredient line (quantity × unit cost)."""
    return round(quantity * unit_cost, 4)


def calculate_recipe_cost(
    ingredients_df: pd.DataFrame,
    yield_grams: float | None,
    portion_size_g: float | None,
    yield_portions: float = 1.0,
    suggested_sell_price: float | None = None,
) -> CostingResult:
    """Calculate full recipe costing from ingredient lines."""
    if ingredients_df.empty:
        lines = pd.DataFrame(
            columns=[
                "ingredient_name",
                "quantity",
                "unit",
                "unit_cost",
                "line_cost",
            ]
        )
        portions = compute_portions(yield_grams, portion_size_g, yield_portions)
        return CostingResult(
            portions=portions,
            total_food_cost=0.0,
            cost_per_portion=0.0,
            food_cost_pct=None,
            gross_margin_per_portion=None,
            total_calories=None,
            calories_per_portion=None,
            calories_estimated=False,
            ingredient_lines=lines,
        )

    lines = ingredients_df.copy()
    lines["unit_cost"] = pd.to_numeric(lines["unit_cost"], errors="coerce").fillna(0.0)
    lines["quantity"] = pd.to_numeric(lines["quantity"], errors="coerce").fillna(0.0)
    lines["line_cost"] = lines.apply(
        lambda r: line_food_cost(r["quantity"], r["unit_cost"]),
        axis=1,
    )

    total_food_cost = round(float(lines["line_cost"].sum()), 2)
    portions = compute_portions(yield_grams, portion_size_g, yield_portions)
    cost_per_portion = round(total_food_cost / portions, 2) if portions else 0.0

    food_cost_pct = None
    gross_margin = None
    if suggested_sell_price and suggested_sell_price > 0:
        food_cost_pct = round((cost_per_portion / suggested_sell_price) * 100, 1)
        gross_margin = round(suggested_sell_price - cost_per_portion, 2)

    total_calories, calories_per_portion, calories_estimated = calculate_recipe_calories(
        lines, portions
    )
    lines = add_line_calories(lines)

    return CostingResult(
        portions=round(portions, 2),
        total_food_cost=total_food_cost,
        cost_per_portion=cost_per_portion,
        food_cost_pct=food_cost_pct,
        gross_margin_per_portion=gross_margin,
        total_calories=total_calories,
        calories_per_portion=calories_per_portion,
        calories_estimated=calories_estimated,
        ingredient_lines=lines,
    )


def scale_ingredients(
    ingredients_df: pd.DataFrame,
    current_portions: float,
    target_portions: float,
) -> pd.DataFrame:
    """Scale ingredient quantities to a new portion count."""
    if ingredients_df.empty or current_portions <= 0:
        return ingredients_df

    factor = target_portions / current_portions
    scaled = ingredients_df.copy()
    scaled["quantity"] = (
        pd.to_numeric(scaled["quantity"], errors="coerce").fillna(0.0) * factor
    ).round(4)
    return scaled


def scaled_yield_grams(yield_grams: float | None, factor: float) -> float | None:
    if yield_grams is None:
        return None
    return round(yield_grams * factor, 2)


def recipe_to_export_frames(
    recipe: dict[str, Any],
    costing: CostingResult,
) -> dict[str, pd.DataFrame]:
    """Build Excel export sheets for a recipe."""
    summary = pd.DataFrame(
        [
            {"Field": "Recipe", "Value": recipe.get("name", "")},
            {"Field": "Category", "Value": recipe.get("category", "")},
            {"Field": "Yield (g)", "Value": recipe.get("yield_grams", "")},
            {"Field": "Portion size (g)", "Value": recipe.get("portion_size_g", "")},
            {"Field": "Portions", "Value": costing.portions},
            {"Field": "Suggested sell price ($)", "Value": recipe.get("suggested_sell_price", "")},
            {"Field": "Total food cost ($)", "Value": costing.total_food_cost},
            {"Field": "Cost per portion ($)", "Value": costing.cost_per_portion},
            {"Field": "Calories / portion (kcal)", "Value": costing.calories_per_portion},
            {"Field": "Food cost %", "Value": costing.food_cost_pct},
            {"Field": "Gross margin / portion ($)", "Value": costing.gross_margin_per_portion},
        ]
    )

    ingredients = costing.ingredient_lines.copy()
    if not ingredients.empty:
        export_cols = ["ingredient_name", "quantity", "unit", "unit_cost", "line_cost"]
        ingredients = ingredients[[c for c in export_cols if c in ingredients.columns]]

    return {"Summary": summary, "Ingredients": ingredients}