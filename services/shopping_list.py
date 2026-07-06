"""Shopping list generation from recipe ingredients."""

from __future__ import annotations

import pandas as pd


def build_shopping_list(ingredients_df: pd.DataFrame) -> pd.DataFrame:
    """Build a shopping list DataFrame from recipe ingredient lines."""
    if ingredients_df.empty:
        return pd.DataFrame(
            columns=[
                "line_id",
                "ingredient",
                "quantity",
                "unit",
                "unit_cost",
                "est_cost",
                "buy",
            ]
        )

    df = ingredients_df.copy()
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0.0)
    df["unit_cost"] = pd.to_numeric(df["unit_cost"], errors="coerce").fillna(0.0)
    df["est_cost"] = (df["quantity"] * df["unit_cost"]).round(2)

    return pd.DataFrame(
        {
            "line_id": df["id"].astype(int),
            "ingredient": df["ingredient_name"],
            "quantity": df["quantity"],
            "unit": df["unit"],
            "unit_cost": df["unit_cost"],
            "est_cost": df["est_cost"],
            "buy": True,
        }
    )


def apply_exclusions(df: pd.DataFrame, excluded_ids: set[int]) -> pd.DataFrame:
    """Mark items the user already has at home as not needed."""
    out = df.copy()
    if "line_id" in out.columns:
        out["buy"] = ~out["line_id"].isin(excluded_ids)
    return out


def shopping_list_to_text(df: pd.DataFrame, recipe_name: str) -> str:
    """Plain-text shopping list for download."""
    to_buy = df[df["buy"] == True]  # noqa: E712
    lines = [f"Shopping list — {recipe_name}", "=" * 40, ""]
    if to_buy.empty:
        lines.append("(Nothing to buy — you have everything at home!)")
    else:
        for _, row in to_buy.iterrows():
            lines.append(
                f"☐ {row['ingredient']}: {row['quantity']:.2f} {row['unit']} "
                f"(~${row['est_cost']:.2f})"
            )
        lines.extend(["", f"Estimated total: ${to_buy['est_cost'].sum():.2f}"])
    return "\n".join(lines)