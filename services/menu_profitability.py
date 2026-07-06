"""Menu profitability analysis and menu engineering suggestions."""

import hashlib
from datetime import datetime
from typing import Any

import pandas as pd

from locales.food_names import safe_str
from locales.i18n import localize_category, pick_localized_name
from services.recipe_costing import calculate_recipe_cost
from services import recipe_repository as repo

HIGH_MARGIN_PCT = 40.0
LOW_MARGIN_PCT = 25.0
MENU_MATRIX_MARGIN_PCT = 35.0


def _dummy_weekly_sales(recipe_id: int, name: str) -> int:
    """Stable pseudo-random weekly sales (5–50) until real order data exists."""
    seed = hashlib.md5(f"{recipe_id}:{name}".encode()).hexdigest()
    return 5 + int(seed, 16) % 46


def _cost_per_portion(recipe_row: pd.Series) -> float:
    cached = recipe_row.get("cached_cost_per_portion")
    if cached is not None and not pd.isna(cached) and float(cached) > 0:
        return round(float(cached), 2)

    ingredients = repo.get_recipe_ingredients(int(recipe_row["id"]))
    costing = calculate_recipe_cost(
        ingredients,
        recipe_row.get("yield_grams"),
        recipe_row.get("portion_size_g"),
        recipe_row.get("yield_portions") or 1.0,
        recipe_row.get("suggested_sell_price"),
    )
    return costing.cost_per_portion


def apply_margin_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Compute margin value and margin % from cost and selling price."""
    out = df.copy()
    out["Cost per Portion"] = pd.to_numeric(out["Cost per Portion"], errors="coerce").fillna(0.0)
    out["Selling Price"] = pd.to_numeric(out["Selling Price"], errors="coerce").fillna(0.0)
    out["Margin Value"] = (out["Selling Price"] - out["Cost per Portion"]).round(2)
    out["Margin %"] = out.apply(
        lambda r: round(r["Margin Value"] / r["Selling Price"] * 100, 1)
        if r["Selling Price"] > 0
        else None,
        axis=1,
    )
    return out


def build_menu_analysis() -> pd.DataFrame:
    """Load all active recipes with costing, margins, and dummy popularity."""
    recipes = repo.list_recipes()
    if recipes.empty:
        return pd.DataFrame(
            columns=[
                "id",
                "Recipe Name",
                "Cost per Portion",
                "Selling Price",
                "Margin %",
                "Margin Value",
                "Category",
                "Weekly Sales (est.)",
                "Weekly Profit (est.)",
            ]
        )

    rows: list[dict[str, Any]] = []
    for _, r in recipes.iterrows():
        cost = _cost_per_portion(r)
        sell = float(r["suggested_sell_price"] or 0)
        weekly_sales = _dummy_weekly_sales(int(r["id"]), str(r["name"]))
        margin_val = round(sell - cost, 2) if sell > 0 else 0.0
        margin_pct = round(margin_val / sell * 100, 1) if sell > 0 else None

        rows.append(
            {
                "id": int(r["id"]),
                "Recipe Name": pick_localized_name(
                    safe_str(r.get("name")),
                    safe_str(r.get("name_pt")),
                ),
                "Cost per Portion": cost,
                "Selling Price": sell,
                "Margin %": margin_pct,
                "Margin Value": margin_val,
                "Category": localize_category(r.get("category")),
                "Weekly Sales (est.)": weekly_sales,
                "Weekly Profit (est.)": round(margin_val * weekly_sales, 2),
            }
        )

    return pd.DataFrame(rows)


def filter_menu(
    df: pd.DataFrame,
    categories: list[str] | None = None,
    margin_min: float | None = None,
    margin_max: float | None = None,
) -> pd.DataFrame:
    """Apply category and margin % filters."""
    out = df.copy()
    if categories:
        out = out[out["Category"].isin(categories)]
    if margin_min is not None:
        out = out[out["Margin %"].notna() & (out["Margin %"] >= margin_min)]
    if margin_max is not None:
        out = out[out["Margin %"].notna() & (out["Margin %"] <= margin_max)]
    return out


def compute_summary_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Top-level KPIs for the menu dashboard."""
    if df.empty:
        return {
            "avg_margin_pct": None,
            "high_margin_count": 0,
            "low_margin_count": 0,
            "weekly_profit_potential": 0.0,
            "recipe_count": 0,
        }

    valid = df[df["Margin %"].notna()]
    return {
        "avg_margin_pct": round(float(valid["Margin %"].mean()), 1) if not valid.empty else None,
        "high_margin_count": int((valid["Margin %"] > HIGH_MARGIN_PCT).sum()),
        "low_margin_count": int((valid["Margin %"] < LOW_MARGIN_PCT).sum()),
        "weekly_profit_potential": round(float(df["Weekly Profit (est.)"].sum()), 2),
        "recipe_count": len(df),
    }


def menu_engineering_suggestions(df: pd.DataFrame) -> pd.DataFrame:
    """
    BCG-style menu matrix using margin % and dummy weekly sales.

    - Stars → Promote
    - Puzzles → Improve marketing
    - Plowhorses → Review pricing / cost
    - Dogs → Consider removing
    """
    if df.empty:
        return pd.DataFrame(
            columns=[
                "Recipe Name",
                "Category",
                "Margin %",
                "Weekly Sales (est.)",
                "Quadrant",
                "Recommendation",
            ]
        )

    working = df[df["Margin %"].notna()].copy()
    if working.empty:
        return pd.DataFrame(
            columns=[
                "Recipe Name",
                "Category",
                "Margin %",
                "Weekly Sales (est.)",
                "Quadrant",
                "Recommendation",
            ]
        )

    sales_median = working["Weekly Sales (est.)"].median()
    high_margin = working["Margin %"] >= MENU_MATRIX_MARGIN_PCT
    high_popularity = working["Weekly Sales (est.)"] >= sales_median

    def classify(row: pd.Series) -> tuple[str, str]:
        hm = row["Margin %"] >= MENU_MATRIX_MARGIN_PCT
        hp = row["Weekly Sales (est.)"] >= sales_median
        if hm and hp:
            return "Star", "Promote — feature on menu, social media, and weekly specials"
        if hm and not hp:
            return "Puzzle", "Improve — strong margin but low sales; boost visibility and descriptions"
        if not hm and hp:
            return "Plowhorse", "Review — popular but thin margin; raise price or reduce food cost"
        return "Dog", "Remove — low margin and low sales; replace with a stronger item"

    quadrants = working.apply(classify, axis=1, result_type="expand")
    working["Quadrant"] = quadrants[0]
    working["Recommendation"] = quadrants[1]

    return working[
        [
            "Recipe Name",
            "Category",
            "Margin %",
            "Weekly Sales (est.)",
            "Quadrant",
            "Recommendation",
        ]
    ].sort_values(["Quadrant", "Margin %"], ascending=[True, False])


def build_export_sheets(
    menu_df: pd.DataFrame,
    suggestions_df: pd.DataFrame,
    metrics: dict[str, Any],
) -> dict[str, pd.DataFrame]:
    """Build Excel workbook sheets for menu analysis export."""
    summary = pd.DataFrame(
        [
            {"Metric": "Recipes analysed", "Value": metrics["recipe_count"]},
            {"Metric": "Average margin %", "Value": metrics["avg_margin_pct"]},
            {"Metric": f"High-margin recipes (>{HIGH_MARGIN_PCT}%)", "Value": metrics["high_margin_count"]},
            {"Metric": f"Low-margin recipes (<{LOW_MARGIN_PCT}%)", "Value": metrics["low_margin_count"]},
            {"Metric": "Est. weekly profit potential ($)", "Value": metrics["weekly_profit_potential"]},
            {"Metric": "Exported at", "Value": datetime.now().strftime("%Y-%m-%d %H:%M")},
        ]
    )
    menu_export = menu_df.drop(columns=["id"], errors="ignore")
    return {
        "Summary": summary,
        "Menu Analysis": menu_export,
        "Suggestions": suggestions_df,
    }