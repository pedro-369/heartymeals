"""Content localization for recipe/ingredient display names."""

from __future__ import annotations

import pandas as pd

from locales.food_names import safe_str
from locales.i18n import pick_localized_name


def localize_recipes_df(df: pd.DataFrame) -> pd.DataFrame:
    """Add a localized display_name column for recipe lists."""
    if df.empty:
        return df
    out = df.copy()
    if "name_pt" not in out.columns:
        out["name_pt"] = out["name"].fillna("").astype(str) if "name" in out.columns else ""
    out["display_name"] = out.apply(
        lambda r: pick_localized_name(safe_str(r.get("name")), safe_str(r.get("name_pt"))),
        axis=1,
    )
    return out


def localize_ingredients_df(df: pd.DataFrame) -> pd.DataFrame:
    """Apply active language to ingredient_name column for display."""
    if df.empty or "ingredient_name" not in df.columns:
        return df
    out = df.copy()
    if "ingredient_name_pt" not in out.columns:
        out["ingredient_name_pt"] = ""
    out["ingredient_name"] = out.apply(
        lambda r: pick_localized_name(
            safe_str(r.get("ingredient_name")),
            safe_str(r.get("ingredient_name_pt")),
        ),
        axis=1,
    )
    return out