"""Financial and operational reports."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from database.connection import query_df
from locales.i18n import init_language, t
from ui.brand import inject_brand_theme, render_page_header
from ui.sidebar import render_app_sidebar
from utils.config import EXPORTS_DIR

st.set_page_config(page_title="Reports · HeartyFlow", layout="wide")
init_language()
inject_brand_theme()
render_app_sidebar()

render_page_header(t("reports.title"), t("reports.caption"))

tab_costs, tab_margins, tab_feedback = st.tabs(
    [t("reports.tab.costs"), t("reports.tab.margins"), t("reports.tab.feedback")]
)

with tab_costs:
    from reports.recipe_cost import build_recipe_cost_report

    st.dataframe(build_recipe_cost_report(), use_container_width=True, hide_index=True)

with tab_margins:
    df = query_df(
        """
        SELECT
            m.name AS menu,
            mi.name AS item,
            mi.sell_price,
            mi.food_cost,
            mi.total_cost,
            mi.gross_margin,
            mi.margin_pct,
            mi.food_cost_pct
        FROM menu_items mi
        JOIN menus m ON m.id = mi.menu_id
        WHERE mi.is_active = 1
        ORDER BY m.week_start DESC, mi.sort_order
        """
    )
    if df.empty:
        st.info(t("reports.margins.empty"))
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)

with tab_feedback:
    df = query_df(
        """
        SELECT
            f.rating,
            f.comment,
            f.locale,
            c.name AS customer,
            mi.name AS menu_item,
            f.created_at
        FROM feedback f
        LEFT JOIN customers c ON c.id = f.customer_id
        LEFT JOIN menu_items mi ON mi.id = f.menu_item_id
        ORDER BY f.created_at DESC
        """
    )
    if df.empty:
        st.info(t("reports.feedback.empty"))
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)

st.caption(t("reports.exports_note", path=EXPORTS_DIR))