"""Recipe Costing — technical sheets, shopping lists, costing, and Excel import."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from database.connection import init_db
from services.recipe_costing import (
    RECIPE_CATEGORIES,
    UNITS,
    calculate_recipe_cost,
    recipe_to_export_frames,
    scale_ingredients,
    scaled_yield_grams,
)
from services import recipe_repository as repo
from services.shopping_list import (
    apply_exclusions,
    build_shopping_list,
    shopping_list_to_text,
)
from locales.food_names import safe_str
from locales.i18n import (
    init_language,
    localize_category,
    pick_localized_name,
    render_language_switcher,
    t,
)
from ui.brand import inject_brand_theme, render_page_header, render_sidebar_brand
from ui.recipe_browser import render_recipe_browser
from ui.recipe_styles import inject_styles
from utils.config import EXPORTS_DIR, IMPORTS_DIR
from utils.excel_io import export_workbook, read_excel

# Paths defined here — never import DEFAULT_FICHAS_FILE from utils.config (avoids stale-cache ImportError).
FICHAS_DIR = ROOT / "FICHAS TECNICAS"
DEFAULT_FICHAS_FILE = FICHAS_DIR / "Fichas Técnicas.xlsx"

st.set_page_config(page_title="Recipe Costing · HeartyFlow", layout="wide")
init_language()
inject_brand_theme()
inject_styles()
init_db()
repo.ensure_db()

# ── Session state ─────────────────────────────────────────────────────────────

if "selected_recipe_id" not in st.session_state:
    st.session_state.selected_recipe_id = None
if "confirm_delete" not in st.session_state:
    st.session_state.confirm_delete = False
if "recipe_nutrition_refreshed" not in st.session_state:
    repo.refresh_all_active_recipe_caches()
    st.session_state.recipe_nutrition_refreshed = True


def _select_recipe(recipe_id: int | None) -> None:
    st.session_state.selected_recipe_id = recipe_id
    st.session_state.confirm_delete = False


def _fmt_currency(value: float | None) -> str:
    return "—" if value is None else f"${value:,.2f}"


def _fmt_pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}%"


def _fmt_calories(value: float | None, estimated: bool = False) -> str:
    if value is None:
        return "—"
    prefix = "~" if estimated else ""
    return f"{prefix}{int(round(value)):,} kcal"


def _shopping_exclude_key(rid: int) -> str:
    return f"shop_exclude_{rid}"


def _get_excluded(rid: int) -> set[int]:
    key = _shopping_exclude_key(rid)
    if key not in st.session_state:
        st.session_state[key] = set()
    return st.session_state[key]


def _localize_ingredients_df(df: pd.DataFrame) -> pd.DataFrame:
    """Apply active language to ingredient_name for display."""
    if df.empty or "ingredient_name" not in df.columns:
        return df
    out = df.copy()
    pt_col = "ingredient_name_pt" if "ingredient_name_pt" in out.columns else None
    out["ingredient_name"] = out.apply(
        lambda r: pick_localized_name(
            safe_str(r["ingredient_name"]),
            safe_str(r[pt_col]) if pt_col else "",
        ),
        axis=1,
    )
    return out


def _render_ficha_header(recipe: dict, costing) -> None:
    name = pick_localized_name(recipe.get("name"), recipe.get("name_pt")) or t("recipe.untitled")
    category = localize_category(recipe.get("category"))
    st.markdown(
        f"""
        <div class="ficha-header">
            <h2>{name}</h2>
            <p>{category} · {t("recipe.ficha_subtitle")}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    specs = [
        (t("recipe.metric.yield"), f"{recipe.get('yield_grams') or '—'} g"),
        (t("recipe.metric.portion"), f"{recipe.get('portion_size_g') or '—'} g"),
        (
            t("recipe.metric.calories"),
            _fmt_calories(costing.calories_per_portion, costing.calories_estimated),
        ),
        (t("recipe.metric.portions"), f"{costing.portions:,.1f}"),
        (t("recipe.metric.total_food_cost"), _fmt_currency(costing.total_food_cost)),
        (t("recipe.metric.cost_per_portion"), _fmt_currency(costing.cost_per_portion)),
        (t("recipe.metric.sell_price"), _fmt_currency(recipe.get("suggested_sell_price"))),
    ]
    for col, (label, value) in zip(cols := [c1, c2, c3, c4, c5, c6, c7], specs):
        col.markdown(
            f'<div class="ficha-stat"><div class="label">{label}</div>'
            f'<div class="value">{value}</div></div>',
            unsafe_allow_html=True,
        )


def _run_fichas_import(selected_path: Path) -> None:
    from services.fichas_importer import format_import_report, import_fichas_excel

    result = import_fichas_excel(selected_path)
    st.session_state["last_fichas_import"] = format_import_report(result)


def _discover_fichas() -> list[Path]:
    from services.fichas_importer import discover_fichas_files

    return discover_fichas_files()


# ── Page header ───────────────────────────────────────────────────────────────

render_page_header(t("recipe.title"), t("recipe.caption"))

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    render_sidebar_brand()
    st.divider()
    render_language_switcher()

    if st.button(t("recipe.new"), use_container_width=True, type="primary"):
        _select_recipe(None)

    st.divider()
    st.markdown(f"**{t('recipe.import_header')}**")
    try:
        fichas_files = _discover_fichas()
    except Exception as exc:
        fichas_files = []
        st.caption(t("recipe.import_unavailable", error=exc))

    if fichas_files:
        sidebar_fichas = st.selectbox(
            t("recipe.workbook"),
            fichas_files,
            format_func=lambda p: p.name,
            key="sidebar_fichas_pick",
        )
        if st.button(t("recipe.import_btn"), use_container_width=True, key="sidebar_import"):
            with st.spinner(t("common.importing")):
                try:
                    _run_fichas_import(sidebar_fichas)
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    if "last_fichas_import" in st.session_state:
        with st.expander(t("recipe.last_import")):
            st.text(st.session_state["last_fichas_import"])

# ── Recipe browser + detail panel ─────────────────────────────────────────────

def _pick_recipe(recipe_id: int) -> None:
    _select_recipe(recipe_id)
    st.rerun()


recipes_df = repo.list_recipes()
col_browse, col_detail = st.columns([1, 2.2], gap="large")

with col_browse:
    render_recipe_browser(
        recipes_df,
        st.session_state.selected_recipe_id,
        _pick_recipe,
    )

with col_detail:
    recipe_id = st.session_state.selected_recipe_id
    is_new = recipe_id is None

    if is_new:
        recipe = {
            "name": "",
            "category": RECIPE_CATEGORIES[0],
            "yield_grams": 1000.0,
            "portion_size_g": 400.0,
            "calories_per_portion": None,
            "suggested_sell_price": 14.99,
            "notes": "",
            "packaging_cost": 0.0,
            "labour_cost": 0.0,
            "prep_minutes": None,
        }
        ingredients_df = pd.DataFrame(
            columns=["id", "ingredient_id", "ingredient_name", "quantity", "unit", "unit_cost"]
        )
    else:
        recipe = repo.get_recipe(recipe_id)
        if not recipe:
            st.error(t("recipe.not_found"))
            st.stop()
        ingredients_df = _localize_ingredients_df(repo.get_recipe_ingredients(recipe_id))

    recipe_display_name = pick_localized_name(
        safe_str(recipe.get("name")),
        safe_str(recipe.get("name_pt")),
    )

    costing = calculate_recipe_cost(
        ingredients_df,
        recipe.get("yield_grams"),
        recipe.get("portion_size_g"),
        recipe.get("yield_portions") or 1.0,
        recipe.get("suggested_sell_price"),
    )

    if not is_new:
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric(t("recipe.metric.cost_per_portion"), _fmt_currency(costing.cost_per_portion))
        m2.metric(
            t("recipe.metric.calories"),
            _fmt_calories(costing.calories_per_portion, costing.calories_estimated),
        )
        m3.metric(t("recipe.metric.margin_pct"), _fmt_pct(
            None if costing.food_cost_pct is None else round(100 - costing.food_cost_pct, 1)
        ))
        m4.metric(t("recipe.metric.total_food_cost"), _fmt_currency(costing.total_food_cost))
        m5.metric(t("recipe.metric.portions"), f"{costing.portions:,.1f}")
        m6.metric(t("recipe.metric.margin_per_portion"), _fmt_currency(costing.gross_margin_per_portion))
        st.divider()

    tab_ficha, tab_shop, tab_edit, tab_scale, tab_io = st.tabs(
        [
            t("recipe.tab.ficha"),
            t("recipe.tab.shopping"),
            t("recipe.tab.edit"),
            t("recipe.tab.scale"),
            t("recipe.tab.io"),
        ]
    )

    with tab_ficha:
        if is_new:
            st.info(t("recipe.info.create_ficha"))
        else:
            _render_ficha_header(recipe, costing)

            if costing.food_cost_pct is not None:
                fc1, fc2, fc3 = st.columns(3)
                fc1.metric(t("recipe.metric.food_cost_pct"), _fmt_pct(costing.food_cost_pct))
                fc2.metric(t("recipe.metric.gross_margin"), _fmt_currency(costing.gross_margin_per_portion))
                fc3.metric(t("recipe.metric.packaging_labour"), _fmt_currency(
                    (recipe.get("packaging_cost") or 0) + (recipe.get("labour_cost") or 0)
                ))

            st.subheader(t("recipe.ingredients"))
            if costing.ingredient_lines.empty:
                st.warning(t("recipe.no_ingredients_ficha"))
            else:
                ficha = costing.ingredient_lines.copy()
                ficha["unit_cost"] = ficha["unit_cost"].apply(lambda x: f"${x:.4f}")
                ficha["line_cost"] = ficha["line_cost"].apply(lambda x: f"${x:.2f}")
                if "line_calories" in ficha.columns:
                    ficha["line_calories"] = ficha["line_calories"].apply(
                        lambda x: f"{int(round(x)):,}" if pd.notna(x) else "—"
                    )
                ficha = ficha.rename(columns={
                    "ingredient_name": t("recipe.col.ingredient"),
                    "quantity": t("recipe.col.qty"),
                    "unit": t("recipe.col.unit"),
                    "unit_cost": t("recipe.col.unit_cost"),
                    "line_cost": t("recipe.col.line_cost"),
                    "line_calories": t("recipe.col.calories"),
                })
                display_cols = [
                    t("recipe.col.ingredient"),
                    t("recipe.col.qty"),
                    t("recipe.col.unit"),
                    t("recipe.col.unit_cost"),
                    t("recipe.col.line_cost"),
                    t("recipe.col.calories"),
                ]
                display_cols = [c for c in display_cols if c in ficha.columns]
                st.dataframe(
                    ficha[display_cols],
                    use_container_width=True,
                    hide_index=True,
                )
                if costing.calories_estimated:
                    st.caption(t("recipe.calories.estimated_note"))
                st.caption(
                    t(
                        "recipe.ficha_footer_calories",
                        cost=_fmt_currency(costing.total_food_cost),
                        calories=_fmt_calories(
                            costing.calories_per_portion, costing.calories_estimated
                        ),
                        total_calories=_fmt_calories(costing.total_calories, costing.calories_estimated),
                        batch_yield=recipe.get("yield_grams") or "—",
                        prep=recipe.get("prep_minutes") or "—",
                        notes=recipe.get("notes") or "—",
                    )
                )

    # ══ SHOPPING LIST ═════════════════════════════════════════════════════════════

    with tab_shop:
        if is_new:
            st.info(t("recipe.info.select_shopping"))
        elif ingredients_df.empty:
            st.warning(t("recipe.warn.no_ingredients"))
        else:
            st.markdown(
                f'<div class="shop-banner">{t("recipe.shop.banner")}</div>',
                unsafe_allow_html=True,
            )

            shop_base = build_shopping_list(ingredients_df)
            prior_excluded = _get_excluded(recipe_id)

            st.markdown(f"##### {t('recipe.shop.pantry')}")
            cols = st.columns(2)
            excluded: set[int] = set()
            for idx, (_, row) in enumerate(shop_base.iterrows()):
                lid = int(row["line_id"])
                if cols[idx % 2].checkbox(
                    t("recipe.shop.have", item=row["ingredient"]),
                    value=lid in prior_excluded,
                    key=f"pantry_{recipe_id}_{lid}",
                ):
                    excluded.add(lid)
            st.session_state[_shopping_exclude_key(recipe_id)] = excluded

            shop_final = apply_exclusions(shop_base, excluded)
            to_buy = shop_final[shop_final["buy"] == True]  # noqa: E712

            st.divider()
            st.subheader(t("recipe.shop.list_to_buy"))

            if to_buy.empty:
                st.success(t("recipe.shop.all_set"))
            else:
                display = to_buy[["ingredient", "quantity", "unit", "est_cost"]].copy()
                display.columns = [
                    t("recipe.col.ingredient"),
                    t("recipe.edit.quantity"),
                    t("recipe.col.unit"),
                    t("recipe.col.line_cost"),
                ]
                st.dataframe(display, use_container_width=True, hide_index=True)

                sc1, sc2 = st.columns(2)
                sc1.metric(t("recipe.shop.items_to_buy"), len(to_buy))
                sc2.metric(t("recipe.shop.est_cost"), f"${to_buy['est_cost'].sum():.2f}")

            bc1, bc2, bc3 = st.columns(3)
            if bc1.button(t("recipe.shop.reset"), key="reset_pantry"):
                st.session_state[_shopping_exclude_key(recipe_id)] = set()
                st.rerun()

            list_text = shopping_list_to_text(shop_final, recipe_display_name)
            bc2.download_button(
                t("recipe.shop.download"),
                data=list_text,
                file_name=f"shopping_{recipe_display_name[:30].replace(' ', '_')}.txt",
                use_container_width=True,
            )
            if bc3.button(t("recipe.shop.copy_view"), key="show_txt"):
                st.code(list_text)

    # ══ EDIT RECIPE ═══════════════════════════════════════════════════════════════

    with tab_edit:
        col_form, col_summary = st.columns([2, 1])

        with col_form:
            st.subheader(t("recipe.edit.new") if is_new else t("recipe.edit.details"))
            with st.form("recipe_form"):
                name = st.text_input(t("recipe.edit.name"), value=recipe.get("name") or "")
                category = st.selectbox(
                    t("recipe.edit.category"),
                    RECIPE_CATEGORIES,
                    format_func=localize_category,
                    index=RECIPE_CATEGORIES.index(recipe["category"])
                    if recipe.get("category") in RECIPE_CATEGORIES else 0,
                )
                c1, c2, c3 = st.columns(3)
                yield_grams_in = c1.number_input(t("recipe.edit.yield"), min_value=0.0, value=float(recipe.get("yield_grams") or 0), step=50.0)
                portion_size_in = c2.number_input(t("recipe.edit.portion_size"), min_value=0.0, value=float(recipe.get("portion_size_g") or 0), step=25.0)
                sell_price_in = c3.number_input(t("recipe.edit.sell_price"), min_value=0.0, value=float(recipe.get("suggested_sell_price") or 0), step=0.5, format="%.2f")
                notes_in = st.text_area(t("recipe.edit.notes"), value=recipe.get("notes") or "", height=80)
                submitted = st.form_submit_button(
                    t("recipe.edit.create") if is_new else t("recipe.edit.save"),
                    type="primary",
                    use_container_width=True,
                )

            if submitted:
                if not name.strip():
                    st.error(t("recipe.edit.name_required"))
                else:
                    try:
                        yg = yield_grams_in if yield_grams_in > 0 else None
                        ps = portion_size_in if portion_size_in > 0 else None
                        sp = sell_price_in if sell_price_in > 0 else None
                        if is_new:
                            new_id = repo.create_recipe(name, category, yg, ps, sp, notes_in or None)
                            _select_recipe(new_id)
                        else:
                            repo.update_recipe(recipe_id, name, category, yg, ps, sp, notes_in or None)
                            repo.refresh_recipe_cost_cache(recipe_id)
                        st.success(t("recipe.edit.saved", name=name))
                        st.rerun()
                    except Exception as exc:
                        st.error(t("recipe.edit.save_error", error=exc))

        with col_summary:
            if not is_new:
                st.subheader(t("recipe.edit.cost_summary"))
                st.write(t("recipe.edit.food_cost_portion", cost=_fmt_currency(costing.cost_per_portion)))
                st.metric(
                    t("recipe.metric.calories"),
                    _fmt_calories(costing.calories_per_portion, costing.calories_estimated),
                    help=t("recipe.calories.auto_help"),
                )
                if costing.food_cost_pct is not None:
                    st.metric(t("recipe.metric.food_cost_pct"), _fmt_pct(costing.food_cost_pct))

        if not is_new:
            st.divider()
            st.subheader(t("recipe.edit.manage_ingredients"))
            if not costing.ingredient_lines.empty:
                ing_view = costing.ingredient_lines.rename(columns={
                    "ingredient_name": t("recipe.col.ingredient"),
                    "quantity": t("recipe.col.qty"),
                    "unit": t("recipe.col.unit"),
                    "unit_cost": t("recipe.col.unit_cost"),
                    "line_cost": t("recipe.col.line_cost"),
                })
                st.dataframe(ing_view, use_container_width=True, hide_index=True)

            with st.form("add_ingredient_form"):
                ic1, ic2, ic3, ic4 = st.columns([3, 1, 1, 1])
                ing_name = ic1.text_input(t("recipe.edit.ingredient"))
                ing_qty = ic2.number_input(t("recipe.col.qty"), min_value=0.0, step=0.1, value=100.0)
                ing_unit = ic3.selectbox(t("recipe.col.unit"), UNITS)
                ing_cost = ic4.number_input(t("recipe.col.unit_cost"), min_value=0.0, step=0.01, value=0.0, format="%.4f")
                if st.form_submit_button(t("recipe.edit.add_ingredient"), type="primary"):
                    if ing_name.strip() and ing_qty > 0:
                        repo.add_recipe_ingredient(recipe_id, ing_name, ing_qty, ing_unit, ing_cost)
                        st.rerun()

            if not ingredients_df.empty:
                line_opts = {f"{r['ingredient_name']} ({r['quantity']} {r['unit']})": int(r["id"]) for _, r in ingredients_df.iterrows()}
                sel = st.selectbox(t("recipe.edit.edit_line"), list(line_opts.keys()))
                lid = line_opts[sel]
                lrow = ingredients_df[ingredients_df["id"] == lid].iloc[0]
                with st.form("edit_line"):
                    eq = st.number_input(t("recipe.edit.quantity"), value=float(lrow["quantity"]), min_value=0.0, step=0.1)
                    eu = st.selectbox(t("recipe.col.unit"), UNITS, index=UNITS.index(lrow["unit"]) if lrow["unit"] in UNITS else 0)
                    ec = st.number_input(t("recipe.edit.unit_cost"), value=float(lrow["unit_cost"]), format="%.4f")
                    u, r_ = st.form_submit_button(t("recipe.edit.update")), st.form_submit_button(t("recipe.edit.remove"))
                    if u and eq > 0:
                        repo.update_recipe_ingredient(lid, eq, eu, ec)
                        st.rerun()
                    if r_:
                        repo.delete_recipe_ingredient(lid)
                        st.rerun()

            with st.expander(t("recipe.edit.danger_zone")):
                if st.session_state.confirm_delete:
                    st.warning(t("recipe.edit.delete_confirm", name=recipe_display_name))
                    if st.button(t("recipe.edit.delete_yes"), type="primary"):
                        repo.delete_recipe(recipe_id)
                        _select_recipe(None)
                        st.rerun()
                    if st.button(t("recipe.edit.cancel")):
                        st.session_state.confirm_delete = False
                        st.rerun()
                elif st.button(t("recipe.edit.delete")):
                    st.session_state.confirm_delete = True
                    st.rerun()

    # ══ SCALE ═════════════════════════════════════════════════════════════════════

    with tab_scale:
        if is_new:
            st.info(t("recipe.scale.save_first"))
        elif ingredients_df.empty:
            st.warning(t("recipe.scale.add_ingredients"))
        else:
            st.subheader(t("recipe.scale.title"))
            target = st.number_input(t("recipe.scale.portions"), min_value=1.0, value=float(max(costing.portions, 1)), step=1.0)
            if costing.portions > 0:
                scaled_df = scale_ingredients(ingredients_df, costing.portions, target)
                new_yield = scaled_yield_grams(recipe.get("yield_grams"), target / costing.portions)
                scaled_cost = calculate_recipe_cost(scaled_df, new_yield, recipe.get("portion_size_g"), target, recipe.get("suggested_sell_price"))
                st.dataframe(scaled_df[["ingredient_name", "quantity", "unit"]], use_container_width=True, hide_index=True)
                st.metric(t("recipe.scale.scaled_cost"), _fmt_currency(scaled_cost.total_food_cost))
                if st.button(t("recipe.scale.apply"), type="primary"):
                    repo.update_recipe(
                        recipe_id,
                        recipe["name"],
                        recipe.get("category") or "Other",
                        new_yield,
                        recipe.get("portion_size_g"),
                        recipe.get("suggested_sell_price"),
                        recipe.get("notes"),
                    )
                    repo.replace_recipe_ingredients(recipe_id, scaled_df)
                    st.rerun()

    # ══ IMPORT / EXPORT ═══════════════════════════════════════════════════════════

    with tab_io:
        st.subheader(t("recipe.io.import_all"))
        try:
            fichas_files = _discover_fichas()
        except Exception as exc:
            fichas_files = []
            st.error(t("recipe.io.module_error", error=exc))

        if fichas_files:
            pick = st.selectbox(t("recipe.workbook"), fichas_files, format_func=lambda p: str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name)
            if st.button(t("recipe.import_btn"), type="primary", key="tab_import"):
                with st.spinner(t("common.importing")):
                    try:
                        _run_fichas_import(pick)
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
        else:
            st.warning(t("recipe.io.place_workbook", path=DEFAULT_FICHAS_FILE))

        if "last_fichas_import" in st.session_state:
            st.success(t("recipe.io.complete"))
            st.code(st.session_state["last_fichas_import"])

        if not is_new:
            st.divider()
            if st.button(t("recipe.io.export"), type="primary"):
                sheets = recipe_to_export_frames(recipe, costing)
                fname = f"recipe_{recipe['name'][:20].replace(' ', '_')}_{datetime.now():%Y%m%d}.xlsx"
                path = export_workbook(sheets, fname)
                with open(path, "rb") as f:
                    st.download_button(t("recipe.io.download"), f.read(), file_name=fname)
