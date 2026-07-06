"""HeartyFlow — alternate entry point (uses app/pages/).

Prefer running from project root:
    streamlit run app.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from database.connection import init_db
from locales.i18n import init_language, t
from ui.brand import inject_brand_theme, render_metric_cards, render_page_header, render_welcome_card
from ui.sidebar import render_app_sidebar
from utils.config import APP_NAME, BUSINESS_NAME

st.set_page_config(
    page_title=APP_NAME,
    page_icon="🍲",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()
init_language()
inject_brand_theme()


def main() -> None:
    render_app_sidebar()
    render_page_header(t("home.title"), t("home.caption", business=BUSINESS_NAME))
    render_welcome_card(t("home.welcome"))
    render_metric_cards([
        (t("home.metric.recipes"), _count("recipes")),
        (t("home.metric.ingredients"), _count("ingredients")),
        (t("home.metric.menus"), _count("menus", "status = 'published'")),
    ])
    st.info(t("home.tip"))


def _count(table: str, where: str = "1=1") -> int:
    from database.connection import get_connection

    with get_connection() as conn:
        row = conn.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE {where}").fetchone()
        return int(row["n"]) if row else 0


main()