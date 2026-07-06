"""Hearty Meals / HeartyFlow visual identity — colors, CSS, logo, layout."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from utils.config import APP_NAME, BASE_DIR, BUSINESS_NAME

LOGO_PATH = BASE_DIR / "LOGO" / "hearty meals LOGO.jpg"

# Palette inspired by the Hearty Meals logo
BRAND = {
    "red": "#C62828",
    "red_light": "#EF5350",
    "red_soft": "#FFEBEE",
    "charcoal": "#1F2937",
    "charcoal_soft": "#4B5563",
    "cream": "#FAF8F5",
    "beige": "#F3EDE4",
    "beige_dark": "#E8DFD0",
    "silver": "#9CA3AF",
    "white": "#FFFFFF",
    "success": "#2D6A4F",
}

BRAND_CSS = f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800&display=swap');

    :root {{
        --hf-red: {BRAND['red']};
        --hf-red-soft: {BRAND['red_soft']};
        --hf-charcoal: {BRAND['charcoal']};
        --hf-cream: {BRAND['cream']};
        --hf-beige: {BRAND['beige']};
    }}

    html, body, [class*="css"] {{
        font-family: 'Nunito', system-ui, -apple-system, sans-serif;
    }}

    /* Main area */
    .main .block-container {{
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1180px;
    }}

    h1, h2, h3 {{
        color: {BRAND['charcoal']} !important;
        font-weight: 700 !important;
    }}

    /* Sidebar */
    [data-testid="stSidebar"] {{
        background: linear-gradient(180deg, {BRAND['white']} 0%, {BRAND['beige']} 100%);
        border-right: 1px solid {BRAND['beige_dark']};
    }}

    [data-testid="stSidebar"] [data-testid="stMarkdown"] h5 {{
        color: {BRAND['charcoal']} !important;
        font-weight: 700 !important;
    }}

    /* Primary buttons */
    .stButton > button[kind="primary"] {{
        background: {BRAND['red']} !important;
        border: none !important;
        color: white !important;
        font-weight: 600 !important;
        border-radius: 10px !important;
        transition: background 0.2s ease;
    }}
    .stButton > button[kind="primary"]:hover {{
        background: {BRAND['red_light']} !important;
        color: white !important;
    }}

    .stButton > button[kind="secondary"] {{
        border-radius: 10px !important;
        border-color: {BRAND['beige_dark']} !important;
        color: {BRAND['charcoal']} !important;
    }}

    /* Metrics */
    [data-testid="stMetric"] {{
        background: {BRAND['white']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 14px;
        padding: 0.85rem 1rem;
        box-shadow: 0 2px 8px rgba(31, 41, 55, 0.05);
    }}
    [data-testid="stMetricLabel"] {{
        color: {BRAND['charcoal_soft']} !important;
        font-size: 0.8rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }}
    [data-testid="stMetricValue"] {{
        color: {BRAND['red']} !important;
        font-weight: 800 !important;
    }}

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 0.35rem;
    }}
    .stTabs [data-baseweb="tab"] {{
        border-radius: 10px 10px 0 0;
        font-weight: 600;
        color: {BRAND['charcoal_soft']};
    }}
    .stTabs [aria-selected="true"] {{
        color: {BRAND['red']} !important;
        border-bottom-color: {BRAND['red']} !important;
    }}

    /* Alerts */
    [data-testid="stAlert"] {{
        border-radius: 12px;
    }}

    /* Dataframes */
    [data-testid="stDataFrame"] {{
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 12px;
        overflow: hidden;
    }}

    /* Brand components */
    .hf-sidebar-brand {{
        text-align: center;
        padding: 0.25rem 0 0.5rem 0;
    }}
    .hf-sidebar-brand img {{
        border-radius: 12px;
    }}
    .hf-sidebar-tagline {{
        margin-top: 0.35rem;
        font-size: 0.78rem;
        color: {BRAND['charcoal_soft']};
        font-weight: 600;
        letter-spacing: 0.02em;
    }}
    .hf-sidebar-app {{
        font-size: 0.7rem;
        color: {BRAND['silver']};
        margin-top: 0.15rem;
    }}

    .hf-page-header {{
        display: flex;
        align-items: center;
        gap: 1.1rem;
        margin-bottom: 1.25rem;
        padding: 1rem 1.25rem;
        background: {BRAND['white']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 16px;
        box-shadow: 0 4px 14px rgba(31, 41, 55, 0.06);
    }}
    .hf-page-header img {{
        border-radius: 10px;
    }}
    .hf-page-title {{
        font-size: 1.75rem;
        font-weight: 800;
        color: {BRAND['charcoal']};
        line-height: 1.2;
        margin: 0;
    }}
    .hf-page-caption {{
        font-size: 0.95rem;
        color: {BRAND['charcoal_soft']};
        margin-top: 0.25rem;
    }}

    .hf-card {{
        background: {BRAND['white']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 16px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1rem;
        box-shadow: 0 4px 14px rgba(31, 41, 55, 0.05);
    }}
    .hf-card-warm {{
        background: linear-gradient(135deg, {BRAND['red_soft']} 0%, {BRAND['white']} 55%);
        border: 1px solid #FFCDD2;
        border-radius: 16px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1rem;
    }}
    .hf-card h3 {{
        color: {BRAND['red']} !important;
        margin-top: 0 !important;
        font-size: 1.05rem !important;
    }}

    .hf-metric-card {{
        background: {BRAND['white']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 14px;
        padding: 1.1rem 1.25rem;
        text-align: center;
        box-shadow: 0 3px 10px rgba(31, 41, 55, 0.05);
        height: 100%;
    }}
    .hf-metric-label {{
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: {BRAND['charcoal_soft']};
    }}
    .hf-metric-value {{
        font-size: 2rem;
        font-weight: 800;
        color: {BRAND['red']};
        margin-top: 0.35rem;
        line-height: 1;
    }}

    .hf-divider {{
        border: none;
        border-top: 1px solid {BRAND['beige_dark']};
        margin: 0.75rem 0;
    }}
</style>
"""


def inject_brand_theme() -> None:
    """Inject global Hearty Meals CSS once per session."""
    if st.session_state.get("_hf_brand_css"):
        return
    st.session_state["_hf_brand_css"] = True
    st.markdown(BRAND_CSS, unsafe_allow_html=True)


def _logo_exists() -> bool:
    return LOGO_PATH.is_file()


def render_sidebar_brand(*, show_app_name: bool = True) -> None:
    """Prominent logo block for the sidebar."""
    inject_brand_theme()
    st.markdown('<div class="hf-sidebar-brand">', unsafe_allow_html=True)
    if _logo_exists():
        st.image(str(LOGO_PATH), use_container_width=True)
    else:
        st.markdown(f"### 🍲 {BUSINESS_NAME}")
    st.markdown(
        f'<p class="hf-sidebar-tagline">{BUSINESS_NAME} · Ottawa, ON</p>',
        unsafe_allow_html=True,
    )
    if show_app_name:
        st.markdown(
            f'<p class="hf-sidebar-app">{APP_NAME} internal hub</p>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


def render_page_header(title: str, caption: str | None = None) -> None:
    """Page title row with a smaller logo in the main content area."""
    inject_brand_theme()
    col_logo, col_text = st.columns([1, 6], vertical_alignment="center")
    with col_logo:
        if _logo_exists():
            st.image(str(LOGO_PATH), width=72)
        else:
            st.markdown("### 🍲")
    with col_text:
        cap_html = (
            f'<p class="hf-page-caption">{caption}</p>' if caption else ""
        )
        st.markdown(
            f'<div class="hf-page-header" style="display:block;padding:0.85rem 0;border:none;'
            f'box-shadow:none;background:transparent;">'
            f'<p class="hf-page-title">{title}</p>{cap_html}</div>',
            unsafe_allow_html=True,
        )


def render_welcome_card(markdown_text: str) -> None:
    """Warm intro card for the home dashboard."""
    inject_brand_theme()
    st.markdown(
        f'<div class="hf-card-warm">{markdown_text}</div>',
        unsafe_allow_html=True,
    )


def render_metric_cards(metrics: list[tuple[str, str | int]]) -> None:
    """Row of branded metric cards."""
    inject_brand_theme()
    cols = st.columns(len(metrics))
    for col, (label, value) in zip(cols, metrics):
        with col:
            st.markdown(
                f'<div class="hf-metric-card">'
                f'<div class="hf-metric-label">{label}</div>'
                f'<div class="hf-metric-value">{value}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )


def render_content_card(content: str, *, title: str | None = None) -> None:
    """Generic content card wrapper."""
    inject_brand_theme()
    title_html = f"<h3>{title}</h3>" if title else ""
    st.markdown(
        f'<div class="hf-card">{title_html}{content}</div>',
        unsafe_allow_html=True,
    )