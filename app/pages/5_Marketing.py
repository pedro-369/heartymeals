"""Bilingual marketing content page."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st

from locales.i18n import init_language, t
from ui.brand import inject_brand_theme, render_page_header
from ui.sidebar import render_app_sidebar
from marketing.templates import (
    BUSINESS_TAGLINE_EN,
    BUSINESS_TAGLINE_PT,
    MENU_BLURB_TEMPLATE_EN,
    MENU_BLURB_TEMPLATE_PT,
    SOCIAL_HASHTAGS,
)

st.set_page_config(page_title="Marketing · HeartyFlow", layout="wide")
init_language()
inject_brand_theme()
render_app_sidebar()

render_page_header(t("marketing.title"), t("marketing.caption"))

col_en, col_pt = st.columns(2)

with col_en:
    with st.container(border=True):
        st.subheader(t("marketing.en"))
        st.write(BUSINESS_TAGLINE_EN)
        meal_name = st.text_input(t("marketing.meal_en"), "Lemon Herb Chicken")
        description = st.text_area(t("marketing.desc_en"), "Grilled chicken with roasted vegetables and quinoa.")
        deadline = st.text_input(t("marketing.deadline"), "Thursday 6 PM")
        if st.button(t("marketing.generate_en")):
            st.success(
                MENU_BLURB_TEMPLATE_EN.format(
                    meal_name=meal_name,
                    description=description,
                    deadline=deadline,
                )
            )

with col_pt:
    with st.container(border=True):
        st.subheader(t("marketing.pt"))
        st.write(BUSINESS_TAGLINE_PT)
        meal_name_pt = st.text_input(t("marketing.meal_pt"), "Frango com Ervas e Limão")
        description_pt = st.text_area(t("marketing.desc_pt"), "Frango grelhado com legumes assados e quinoa.")
        if st.button(t("marketing.generate_pt")):
            st.success(
                MENU_BLURB_TEMPLATE_PT.format(
                    meal_name=meal_name_pt,
                    description=description_pt,
                    deadline=deadline,
                )
            )

st.divider()
st.write(t("marketing.hashtags"), " ".join(SOCIAL_HASHTAGS))