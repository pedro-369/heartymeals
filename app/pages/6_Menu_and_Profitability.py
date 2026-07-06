"""Menu & Profitability — margin analysis, price editing, and menu engineering."""

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from database.connection import init_db
from services.menu_profitability import (
    HIGH_MARGIN_PCT,
    LOW_MARGIN_PCT,
    MENU_MATRIX_MARGIN_PCT,
    apply_margin_columns,
    build_export_sheets,
    build_menu_analysis,
    compute_summary_metrics,
    filter_menu,
    menu_engineering_suggestions,
)
from locales.i18n import init_language, render_language_switcher, t
from ui.brand import inject_brand_theme, render_page_header, render_sidebar_brand
from services.recipe_costing import RECIPE_CATEGORIES
from services import recipe_repository as repo
from utils.config import EXPORTS_DIR
from utils.excel_io import export_workbook

st.set_page_config(page_title="Menu & Profitability · HeartyFlow", layout="wide")

init_language()
inject_brand_theme()
init_db()
repo.ensure_db()

render_page_header(t("menu.title"), t("menu.caption"))

# Load base data from SQLite ----------------------------------------------------

base_df = build_menu_analysis()

if base_df.empty:
    st.warning(t("menu.no_recipes"))
    st.stop()

# Sidebar filters ---------------------------------------------------------------

with st.sidebar:
    render_sidebar_brand()
    st.divider()
    render_language_switcher()

    st.subheader(t("menu.filters"))

    all_categories = sorted(base_df["Category"].dropna().unique().tolist())
    selected_categories = st.multiselect(
        t("menu.filter.category"),
        options=all_categories,
        default=all_categories,
    )

    st.markdown(f"**{t('menu.filter.margin_range')}**")
    use_margin_filter = st.checkbox(t("menu.filter.by_margin"), value=False)
    margin_min, margin_max = 0.0, 100.0
    if use_margin_filter:
        margin_min = st.slider(t("menu.filter.margin_min"), 0.0, 100.0, 0.0, 1.0)
        margin_max = st.slider(t("menu.filter.margin_max"), 0.0, 100.0, 100.0, 1.0)
        if margin_min > margin_max:
            st.error(t("menu.filter.margin_error"))

    st.divider()
    weekly_sales_input = st.number_input(
        t("menu.filter.sales_mult"),
        min_value=1,
        max_value=500,
        value=1,
        help=t("menu.filter.sales_help"),
    )

# Apply filters and optional sales scaling --------------------------------------

filtered = filter_menu(
    base_df,
    categories=selected_categories if selected_categories else None,
    margin_min=margin_min if use_margin_filter else None,
    margin_max=margin_max if use_margin_filter else None,
)

if weekly_sales_input != 1:
    filtered = filtered.copy()
    filtered["Weekly Sales (est.)"] = (
        filtered["Weekly Sales (est.)"] * weekly_sales_input
    ).astype(int)
    filtered = apply_margin_columns(filtered)
    filtered["Weekly Profit (est.)"] = (
        filtered["Margin Value"] * filtered["Weekly Sales (est.)"]
    ).round(2)

# Merge live edits from data editor (recalculate margins before display) --------

editor_key = "menu_profit_editor"
if editor_key in st.session_state:
    edited_raw = pd.DataFrame(st.session_state[editor_key])
    if "id" in edited_raw.columns and not edited_raw.empty:
        price_map = edited_raw.set_index("id")["Selling Price"].to_dict()
        filtered = filtered.copy()
        filtered["Selling Price"] = filtered["id"].map(price_map).fillna(filtered["Selling Price"])

filtered = apply_margin_columns(filtered)
filtered["Weekly Profit (est.)"] = (
    filtered["Margin Value"] * filtered["Weekly Sales (est.)"]
).round(2)

# Summary metrics ---------------------------------------------------------------

metrics = compute_summary_metrics(filtered)

m1, m2, m3, m4 = st.columns(4)
m1.metric(
    t("menu.metric.avg_margin"),
    f"{metrics['avg_margin_pct']:.1f}%" if metrics["avg_margin_pct"] is not None else "—",
)
m2.metric(t("menu.metric.high_margin", pct=HIGH_MARGIN_PCT), metrics["high_margin_count"])
m3.metric(t("menu.metric.low_margin", pct=LOW_MARGIN_PCT), metrics["low_margin_count"])
m4.metric(t("menu.metric.weekly_profit"), f"${metrics['weekly_profit_potential']:,.2f}")

st.divider()

# Editable menu table -----------------------------------------------------------

st.subheader(t("menu.overview"))
st.caption(t("menu.overview_caption"))

display_cols = [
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

table_df = filtered[display_cols].copy()

edited_df = st.data_editor(
    table_df,
    key=editor_key,
    use_container_width=True,
    hide_index=True,
    num_rows="fixed",
    column_config={
        "id": None,
        "Recipe Name": st.column_config.TextColumn("Recipe Name", disabled=True),
        "Cost per Portion": st.column_config.NumberColumn(
            "Cost / Portion ($)", format="$%.2f", disabled=True
        ),
        "Selling Price": st.column_config.NumberColumn(
            "Selling Price ($)", format="$%.2f", min_value=0.0, step=0.5
        ),
        "Margin %": st.column_config.NumberColumn("Margin %", format="%.1f%%", disabled=True),
        "Margin Value": st.column_config.NumberColumn(
            "Margin ($)", format="$%.2f", disabled=True
        ),
        "Category": st.column_config.TextColumn("Category", disabled=True),
        "Weekly Sales (est.)": st.column_config.NumberColumn(
            "Weekly Sales", disabled=True
        ),
        "Weekly Profit (est.)": st.column_config.NumberColumn(
            "Weekly Profit ($)", format="$%.2f", disabled=True
        ),
    },
)

# Live margin preview from current editor state ---------------------------------

live_df = apply_margin_columns(edited_df)
live_df["Weekly Profit (est.)"] = (
    live_df["Margin Value"] * live_df["Weekly Sales (est.)"]
).round(2)

price_changes = []
for _, row in live_df.iterrows():
    orig = base_df.loc[base_df["id"] == row["id"], "Selling Price"]
    if orig.empty:
        continue
    old_price = float(orig.iloc[0])
    new_price = float(row["Selling Price"])
    if abs(old_price - new_price) > 0.001:
        price_changes.append(
            {
                "id": int(row["id"]),
                "name": row["Recipe Name"],
                "old": old_price,
                "new": new_price,
                "margin_pct": row["Margin %"],
            }
        )

if price_changes:
    with st.expander(t("menu.pending_changes", count=len(price_changes)), expanded=True):
        for ch in price_changes:
            st.write(
                f"**{ch['name']}**: ${ch['old']:.2f} → ${ch['new']:.2f} "
                f"(margin {ch['margin_pct']:.1f}%)"
                if ch["margin_pct"] is not None
                else f"**{ch['name']}**: ${ch['old']:.2f} → ${ch['new']:.2f}"
            )

    if st.button(t("menu.save_prices"), type="primary"):
        for ch in price_changes:
            repo.update_selling_price(ch["id"], ch["new"])
        st.success(t("menu.saved_prices", count=len(price_changes)))
        if editor_key in st.session_state:
            del st.session_state[editor_key]
        st.rerun()

# Export ------------------------------------------------------------------------

export_col1, export_col2 = st.columns([1, 3])
with export_col1:
    if st.button(t("menu.export"), use_container_width=True):
        suggestions = menu_engineering_suggestions(live_df)
        sheets = build_export_sheets(live_df, suggestions, compute_summary_metrics(live_df))
        filename = f"menu_analysis_{datetime.now():%Y%m%d_%H%M}.xlsx"
        path = export_workbook(sheets, filename)
        st.session_state["menu_export_path"] = str(path)
        st.session_state["menu_export_name"] = filename

if "menu_export_path" in st.session_state:
    with open(st.session_state["menu_export_path"], "rb") as f:
        st.download_button(
            t("menu.download"),
            data=f.read(),
            file_name=st.session_state["menu_export_name"],
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    st.caption(t("menu.export_saved", path=EXPORTS_DIR))

st.divider()

# Menu engineering suggestions --------------------------------------------------

st.subheader(t("menu.suggestions"))
st.caption(t("menu.suggestions_caption"))

suggestions_df = menu_engineering_suggestions(live_df)

if suggestions_df.empty:
    st.info(t("menu.suggestions.empty"))
else:
    quadrant_colors = {
        "Star": "🌟",
        "Puzzle": "🧩",
        "Plowhorse": "🐴",
        "Dog": "📉",
    }

    for quadrant in ["Star", "Puzzle", "Plowhorse", "Dog"]:
        subset = suggestions_df[suggestions_df["Quadrant"] == quadrant]
        if subset.empty:
            continue
        icon = quadrant_colors.get(quadrant, "")
        st.markdown(f"#### {icon} {quadrant}s ({len(subset)})")
        st.dataframe(
            subset.drop(columns=["Quadrant"]),
            use_container_width=True,
            hide_index=True,
            column_config={
                "Margin %": st.column_config.NumberColumn(format="%.1f%%"),
                "Weekly Sales (est.)": st.column_config.NumberColumn(format="%d"),
            },
        )

    with st.expander(t("menu.how_it_works")):
        st.markdown(
            f"""
            | Quadrant | Meaning | Action |
            |----------|---------|--------|
            | **Star** | High margin (≥{MENU_MATRIX_MARGIN_PCT:.0f}%) + high sales | Promote on menu and marketing |
            | **Puzzle** | High margin + low sales | Improve descriptions, photos, placement |
            | **Plowhorse** | Low margin + high sales | Raise price or reduce ingredient cost |
            | **Dog** | Low margin + low sales | Consider removing from rotation |

            Sales estimates use placeholder data until HeartyFlow tracks real orders.
            """
        )