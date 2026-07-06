"""Shared CSS for Recipe Costing / technical sheet views."""

from ui.brand import BRAND, inject_brand_theme

FICHA_CSS = f"""
<style>
    .ficha-header {{
        background: linear-gradient(135deg, {BRAND['charcoal']} 0%, {BRAND['red']} 100%);
        color: #ffffff;
        padding: 1.25rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 1rem;
        box-shadow: 0 4px 14px rgba(198, 40, 40, 0.2);
    }}
    .ficha-header h2 {{ margin: 0; color: #fff !important; font-size: 1.5rem; font-weight: 800; }}
    .ficha-header p {{ margin: 0.35rem 0 0 0; opacity: 0.92; font-size: 0.95rem; }}
    .ficha-stat {{
        background: {BRAND['white']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 12px;
        padding: 0.85rem 1rem;
        text-align: center;
        box-shadow: 0 2px 8px rgba(31, 41, 55, 0.04);
    }}
    .ficha-stat .label {{
        font-size: 0.75rem;
        color: {BRAND['charcoal_soft']};
        text-transform: uppercase;
        letter-spacing: 0.04em;
        font-weight: 600;
    }}
    .ficha-stat .value {{
        font-size: 1.15rem;
        font-weight: 700;
        color: {BRAND['red']};
        margin-top: 0.2rem;
    }}
    .shop-banner {{
        background: {BRAND['red_soft']};
        border-left: 4px solid {BRAND['red']};
        padding: 0.75rem 1rem;
        border-radius: 0 12px 12px 0;
        margin-bottom: 1rem;
        color: {BRAND['charcoal']};
    }}
    .recipe-browser-panel {{
        background: {BRAND['white']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 14px;
        padding: 1rem 1rem 0.5rem 1rem;
        margin-bottom: 1rem;
        box-shadow: 0 2px 10px rgba(31, 41, 55, 0.05);
    }}
    .recipe-browser-panel h4 {{
        margin: 0 0 0.75rem 0 !important;
        font-size: 1rem !important;
        color: {BRAND['charcoal']} !important;
    }}
    .recipe-browser-total {{
        font-size: 0.8rem;
        color: {BRAND['charcoal_soft']};
        margin-bottom: 0.75rem;
    }}
    .recipe-card-metrics {{
        display: flex;
        flex-wrap: wrap;
        gap: 0.35rem 0.65rem;
        font-size: 0.72rem;
        color: {BRAND['charcoal_soft']};
        margin: -0.35rem 0 0.5rem 0;
        padding-left: 0.15rem;
    }}
    .recipe-card-metrics span {{
        background: {BRAND['cream']};
        border: 1px solid {BRAND['beige_dark']};
        border-radius: 6px;
        padding: 0.15rem 0.45rem;
        white-space: nowrap;
    }}
    .recipe-card-metrics .metric-cost {{
        color: {BRAND['red']};
        font-weight: 700;
    }}
    div[data-testid="stExpander"] details {{
        border: 1px solid {BRAND['beige_dark']} !important;
        border-radius: 10px !important;
        background: {BRAND['cream']} !important;
        margin-bottom: 0.45rem !important;
    }}
    div[data-testid="stExpander"] summary {{
        font-weight: 700 !important;
        color: {BRAND['charcoal']} !important;
    }}
</style>
"""


def inject_styles() -> None:
    import streamlit as st

    inject_brand_theme()
    st.markdown(FICHA_CSS, unsafe_allow_html=True)