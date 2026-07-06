"""Internationalization helpers for HeartyFlow."""

from __future__ import annotations

import streamlit as st

from locales.food_names import safe_str, to_english, to_portuguese
from locales.translations import TRANSLATIONS

LANG_SESSION_KEY = "app_language"
DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("en", "pt")


def init_language() -> str:
    """Ensure session language is set; default English."""
    if LANG_SESSION_KEY not in st.session_state:
        st.session_state[LANG_SESSION_KEY] = DEFAULT_LANG
    lang = st.session_state[LANG_SESSION_KEY]
    if lang not in SUPPORTED_LANGS:
        st.session_state[LANG_SESSION_KEY] = DEFAULT_LANG
        lang = DEFAULT_LANG
    return lang


def get_lang() -> str:
    return init_language()


def set_lang(lang: str) -> None:
    if lang in SUPPORTED_LANGS:
        st.session_state[LANG_SESSION_KEY] = lang


def t(key: str, **kwargs: str | float | int) -> str:
    """Translate a key for the active language."""
    lang = get_lang()
    text = TRANSLATIONS.get(lang, TRANSLATIONS["en"]).get(key)
    if text is None:
        text = TRANSLATIONS["en"].get(key, key)
    if kwargs:
        return text.format(**kwargs)
    return text


def localize_category(category: str | None) -> str:
    if not category:
        return t("cat.Other")
    key = f"cat.{category}"
    return t(key) if key in TRANSLATIONS["en"] else category


def pick_localized_name(name: str | None, name_pt: str | None = None) -> str:
    """Pick English or Portuguese display name for recipes and ingredients."""
    en = safe_str(name)
    pt = safe_str(name_pt)

    if get_lang() == "pt":
        label = to_portuguese(en, pt)
        return label or t("common.none")

    # English: use stored EN name when bilingual; else translate from source
    if en and pt and en.lower() != pt.lower():
        return en
    if en:
        return to_english(en) or en
    return t("common.none")


def render_language_switcher(*, show_help: bool = True) -> None:
    """Sidebar language toggle — call at the top of every page sidebar."""
    import streamlit as st

    lang = get_lang()
    st.markdown(f"##### 🌐 {t('lang.label')}")
    c1, c2 = st.columns(2)
    with c1:
        if st.button(
            t("lang.en"),
            key="lang_btn_en",
            use_container_width=True,
            type="primary" if lang == "en" else "secondary",
        ):
            if lang != "en":
                set_lang("en")
                st.rerun()
    with c2:
        if st.button(
            t("lang.pt"),
            key="lang_btn_pt",
            use_container_width=True,
            type="primary" if lang == "pt" else "secondary",
        ):
            if lang != "pt":
                set_lang("pt")
                st.rerun()
    if show_help:
        st.caption(t("lang.help"))
    st.divider()