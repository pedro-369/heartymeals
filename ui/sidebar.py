"""Shared sidebar widgets."""

import streamlit as st

from locales.i18n import render_language_switcher
from ui.brand import render_sidebar_brand


def render_app_sidebar() -> None:
    """Branded sidebar with logo and language switcher."""
    with st.sidebar:
        render_sidebar_brand()
        st.divider()
        render_language_switcher()