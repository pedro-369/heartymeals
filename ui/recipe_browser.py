"""Category-grouped recipe browser with search for Recipe Costing."""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd
import streamlit as st

from locales.food_names import safe_str
from locales.i18n import localize_category, pick_localized_name, t
from services.recipe_costing import RECIPE_CATEGORIES


def _margin_pct(cost_per_portion: float | None, sell_price: float | None) -> float | None:
    if not sell_price or sell_price <= 0 or cost_per_portion is None:
        return None
    return round((1 - cost_per_portion / sell_price) * 100, 1)


def enrich_recipes_for_browse(recipes_df: pd.DataFrame) -> pd.DataFrame:
    """Add display fields used by the category browser."""
    if recipes_df.empty:
        return recipes_df

    out = recipes_df.copy()
    out["display_name"] = out.apply(
        lambda r: pick_localized_name(safe_str(r.get("name")), safe_str(r.get("name_pt"))),
        axis=1,
    )
    out["category_key"] = out["category"].fillna("").astype(str)
    out["margin_pct"] = out.apply(
        lambda r: _margin_pct(r.get("cached_cost_per_portion"), r.get("suggested_sell_price")),
        axis=1,
    )
    return out


def filter_recipes(recipes_df: pd.DataFrame, query: str) -> pd.DataFrame:
    """Filter recipes by localized name or category (works when expanders are collapsed)."""
    q = query.strip().lower()
    if not q or recipes_df.empty:
        return recipes_df

    def _matches(row: pd.Series) -> bool:
        name = safe_str(row.get("display_name", row.get("name"))).lower()
        name_en = safe_str(row.get("name")).lower()
        name_pt = safe_str(row.get("name_pt")).lower()
        cat = safe_str(row.get("category_key", row.get("category"))).lower()
        cat_local = localize_category(row.get("category")).lower()
        return (
            q in name
            or q in name_en
            or q in name_pt
            or q in cat
            or q in cat_local
        )

    return recipes_df[recipes_df.apply(_matches, axis=1)].copy()


def ordered_categories(recipes_df: pd.DataFrame) -> list[str]:
    """Category order: known RECIPE_CATEGORIES first, then extras, then empty."""
    if recipes_df.empty:
        return []

    present = set(recipes_df["category_key"].tolist())
    ordered: list[str] = []
    for cat in RECIPE_CATEGORIES:
        if cat in present:
            ordered.append(cat)
    for cat in sorted(present - set(RECIPE_CATEGORIES) - {""}):
        ordered.append(cat)
    if "" in present:
        ordered.append("")
    return ordered


def _fmt_currency(value: float | None) -> str:
    return t("common.none") if value is None or pd.isna(value) else f"${float(value):,.2f}"


def _fmt_pct(value: float | None) -> str:
    return t("common.none") if value is None or pd.isna(value) else f"{float(value):.1f}%"


def _fmt_calories(value: float | None) -> str:
    return t("common.none") if value is None or pd.isna(value) else f"{int(round(float(value))):,} kcal"


def _category_label(category_key: str, count: int) -> str:
    if not category_key:
        return f"{t('recipe.browser.uncategorized')} ({count})"
    return f"{localize_category(category_key)} ({count})"


def render_recipe_browser(
    recipes_df: pd.DataFrame,
    selected_recipe_id: int | None,
    on_select: Callable[[int], None],
) -> None:
    """Render search bar and expandable category sections with recipe pickers."""
    st.markdown(
        f"""
        <div class="recipe-browser-panel">
            <h4>{t("recipe.browser.title")}</h4>
        </div>
        """,
        unsafe_allow_html=True,
    )

    search_query = st.text_input(
        t("recipe.browser.search"),
        placeholder=t("recipe.browser.search_placeholder"),
        key="recipe_browser_search",
        label_visibility="collapsed",
    )

    if recipes_df.empty:
        st.info(t("recipe.no_recipes"))
        return

    enriched = enrich_recipes_for_browse(recipes_df)
    filtered = filter_recipes(enriched, search_query)
    st.caption(t("recipe.browser.total", count=len(filtered)))

    if filtered.empty:
        st.warning(t("recipe.browser.no_match"))
        return

    searching = bool(search_query.strip())
    categories = ordered_categories(filtered)

    for category_key in categories:
        cat_df = filtered[filtered["category_key"] == category_key].sort_values("display_name")
        if cat_df.empty:
            continue

        contains_selected = (
            selected_recipe_id is not None
            and int(selected_recipe_id) in cat_df["id"].astype(int).tolist()
        )
        expanded = searching or contains_selected

        with st.expander(
            _category_label(category_key, len(cat_df)),
            expanded=expanded,
        ):
            for _, row in cat_df.iterrows():
                rid = int(row["id"])
                is_selected = selected_recipe_id == rid
                metrics_html = (
                    f'<div class="recipe-card-metrics">'
                    f'<span class="metric-cost">{_fmt_currency(row.get("cached_cost_per_portion"))}</span>'
                    f'<span>{_fmt_calories(row.get("calories_per_portion"))}</span>'
                    f'<span>{_fmt_pct(row.get("margin_pct"))}</span>'
                    f"</div>"
                )
                st.markdown(metrics_html, unsafe_allow_html=True)
                if st.button(
                    row["display_name"],
                    key=f"recipe_pick_{rid}",
                    use_container_width=True,
                    type="primary" if is_selected else "secondary",
                ):
                    on_select(rid)