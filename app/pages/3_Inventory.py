"""Inventory management — stock, suppliers, purchases, and alerts."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from locales.i18n import init_language, t
from services import inventory_service as inv
from ui.brand import BRAND, inject_brand_theme, render_page_header
from ui.sidebar import render_app_sidebar
from utils.config import EXPORTS_DIR
from utils.excel_io import export_dataframe

st.set_page_config(page_title="Inventory · HeartyFlow", layout="wide")
init_language()
inject_brand_theme()
inv.ensure_db()
render_app_sidebar()

render_page_header(t("inventory.title"), t("inventory.caption"))

SORT_OPTIONS = {
    "ingredient_name": t("inventory.col.name"),
    "category": t("inventory.col.category"),
    "supplier": t("inventory.col.supplier"),
    "current_stock": t("inventory.col.stock"),
    "reorder_level": t("inventory.col.reorder"),
    "cost_per_unit": t("inventory.col.cost"),
}


def _style_inventory_table(df: pd.DataFrame):
    """Highlight low-stock rows in red."""
    display = df.copy()
    display["status"] = display["is_low_stock"].apply(
        lambda x: t("inventory.status_low") if x else t("inventory.status_ok")
    )
    show = display.rename(
        columns={
            "ingredient_name": t("inventory.col.name"),
            "category": t("inventory.col.category"),
            "supplier": t("inventory.col.supplier"),
            "unit": t("inventory.col.unit"),
            "current_stock": t("inventory.col.stock"),
            "reorder_level": t("inventory.col.reorder"),
            "cost_per_unit": t("inventory.col.cost"),
            "status": t("inventory.col.status"),
        }
    )
    cols = [
        t("inventory.col.name"),
        t("inventory.col.category"),
        t("inventory.col.supplier"),
        t("inventory.col.unit"),
        t("inventory.col.stock"),
        t("inventory.col.reorder"),
        t("inventory.col.cost"),
        t("inventory.col.status"),
    ]
    show = show[cols]

    def _highlight(row: pd.Series) -> list[str]:
        is_low = row[t("inventory.col.status")] == t("inventory.status_low")
        bg = "#FFEBEE" if is_low else ""
        color = BRAND["red"] if is_low else ""
        weight = "bold" if is_low else "normal"
        return [
            f"background-color: {bg}; color: {color}; font-weight: {weight};"
        ] * len(row)

    return show.style.apply(_highlight, axis=1).format(
        {
            t("inventory.col.stock"): "{:,.2f}",
            t("inventory.col.reorder"): "{:,.2f}",
            t("inventory.col.cost"): "${:,.2f}",
        }
    )


def _render_low_stock_alerts() -> None:
    low = inv.get_low_stock()
    st.markdown(f"### 🔴 {t('inventory.low_stock_title')}")
    if low.empty:
        st.success(t("inventory.low_stock_none"))
    else:
        for _, row in low.iterrows():
            alert = t(
                "inventory.low_stock_item",
                name=row["ingredient_name"],
                stock=f"{float(row['current_stock']):.2f}",
                unit=row["unit"],
                reorder=f"{float(row['reorder_level']):.2f}",
            )
            st.markdown(
                f'<div style="background:{BRAND["red_soft"]};border-left:4px solid {BRAND["red"]};'
                f'padding:0.6rem 1rem;border-radius:0 10px 10px 0;margin-bottom:0.4rem;">'
                f"{alert}"
                f"</div>",
                unsafe_allow_html=True,
            )


def _render_export_sort() -> tuple[str, bool]:
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        sort_key = st.selectbox(
            t("inventory.sort_by"),
            options=list(SORT_OPTIONS.keys()),
            format_func=lambda k: SORT_OPTIONS[k],
            key="inv_sort_by",
        )
    with c2:
        ascending = st.toggle(t("inventory.sort_asc"), value=True, key="inv_sort_asc")
    with c3:
        if st.button(t("inventory.export"), use_container_width=True, type="primary"):
            export_df = inv.export_inventory_df()
            fname = f"inventory_{datetime.now():%Y%m%d_%H%M}.xlsx"
            path = export_dataframe(export_df, fname)
            st.session_state["inv_export_path"] = str(path)
            st.session_state["inv_export_name"] = fname
    if "inv_export_path" in st.session_state:
        with open(st.session_state["inv_export_path"], "rb") as f:
            st.download_button(
                t("recipe.io.download"),
                data=f.read(),
                file_name=st.session_state["inv_export_name"],
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="inv_download",
            )
        st.caption(t("inventory.exported", path=EXPORTS_DIR))
    return sort_key, ascending


# ── Low stock alerts ──────────────────────────────────────────────────────────

_render_low_stock_alerts()
st.divider()

sort_key, ascending = _render_export_sort()
inventory_df = inv.list_inventory(sort_by=sort_key, ascending=ascending)

if inventory_df.empty:
    st.info(t("inventory.empty"))
    st.markdown(f"#### {t('inventory.manage_add')}")
    with st.form("add_first_ingredient"):
        name = st.text_input(t("inventory.field.name"))
        c1, c2 = st.columns(2)
        category = c1.selectbox(t("inventory.field.category"), inv.INGREDIENT_CATEGORIES)
        unit = c2.selectbox(t("inventory.field.unit"), inv.STOCK_UNITS)
        supplier = st.text_input(t("inventory.field.supplier"))
        c3, c4, c5 = st.columns(3)
        stock = c3.number_input(t("inventory.field.stock"), min_value=0.0, value=0.0, step=1.0)
        reorder = c4.number_input(t("inventory.field.reorder"), min_value=0.0, value=0.0, step=1.0)
        cost = c5.number_input(t("inventory.field.cost"), min_value=0.0, value=0.0, step=0.01, format="%.2f")
        if st.form_submit_button(t("inventory.btn_create"), type="primary"):
            if not name.strip():
                st.error(t("inventory.name_required"))
            else:
                inv.create_ingredient(name, category, unit, supplier or None, stock, reorder, cost)
                st.success(t("inventory.created", name=name.strip()))
                st.rerun()
else:
    tab_overview, tab_stock, tab_purchase, tab_manage = st.tabs(
        [
            t("inventory.tab.overview"),
            t("inventory.tab.stock"),
            t("inventory.tab.purchase"),
            t("inventory.tab.manage"),
        ]
    )

    # ── Overview tab ──────────────────────────────────────────────────────────

    with tab_overview:
        st.markdown(f"#### {t('inventory.table_title')}")
        st.dataframe(_style_inventory_table(inventory_df), use_container_width=True, hide_index=True)

    # ── Quick stock update ────────────────────────────────────────────────────

    with tab_stock:
        st.markdown(f"#### {t('inventory.quick_stock')}")
        options = {
            f"{r['ingredient_name']} ({r['current_stock']:.2f} {r['unit']})": int(r["ingredient_id"])
            for _, r in inventory_df.iterrows()
        }
        pick = st.selectbox(t("inventory.select_item"), list(options.keys()), key="stock_pick")
        sel_id = options[pick]
        sel_row = inventory_df[inventory_df["ingredient_id"] == sel_id].iloc[0]

        st.markdown(
            t("inventory.current_stock", qty=float(sel_row["current_stock"]), unit=sel_row["unit"])
        )

        if "stock_qty_input" not in st.session_state:
            st.session_state.stock_qty_input = float(sel_row["current_stock"])

        b1, b2, b3, b4, b5 = st.columns(5)
        if b1.button(t("inventory.btn_decrease10"), use_container_width=True):
            st.session_state.stock_qty_input = max(0.0, st.session_state.stock_qty_input - 10)
        if b2.button(t("inventory.btn_decrease"), use_container_width=True):
            st.session_state.stock_qty_input = max(0.0, st.session_state.stock_qty_input - 1)
        if b3.button(t("inventory.btn_increase"), use_container_width=True):
            st.session_state.stock_qty_input += 1
        if b4.button(t("inventory.btn_increase10"), use_container_width=True):
            st.session_state.stock_qty_input += 10
        if b5.button("↺", help="Reset to current", use_container_width=True):
            st.session_state.stock_qty_input = float(sel_row["current_stock"])

        new_qty = st.number_input(
            t("inventory.new_quantity"),
            min_value=0.0,
            value=float(st.session_state.stock_qty_input),
            step=0.5,
            key="stock_qty_field",
        )
        st.session_state.stock_qty_input = new_qty

        if st.button(t("inventory.btn_set"), type="primary", key="stock_set_btn"):
            inv.set_stock(sel_id, new_qty)
            st.success(t("inventory.stock_updated", qty=new_qty, unit=sel_row["unit"]))
            st.rerun()

    # ── Record purchase ───────────────────────────────────────────────────────

    with tab_purchase:
        st.markdown(f"#### {t('inventory.purchase_title')}")
        pur_options = {
            r["ingredient_name"]: int(r["ingredient_id"])
            for _, r in inventory_df.iterrows()
        }
        pur_pick = st.selectbox(t("inventory.select_item"), list(pur_options.keys()), key="pur_pick")
        pur_id = pur_options[pur_pick]
        pur_row = inventory_df[inventory_df["ingredient_id"] == pur_id].iloc[0]

        st.markdown(
            t("inventory.current_stock", qty=float(pur_row["current_stock"]), unit=pur_row["unit"])
        )
        st.caption(f"Avg cost: ${pur_row['cost_per_unit']:.2f} / {pur_row['unit']}")

        with st.form("purchase_form"):
            pc1, pc2 = st.columns(2)
            pur_qty = pc1.number_input(
                t("inventory.purchase_qty"),
                min_value=0.01,
                value=1.0,
                step=0.5,
                key="pur_qty",
            )
            pur_cost = pc2.number_input(
                t("inventory.purchase_unit_cost"),
                min_value=0.0,
                value=float(pur_row["cost_per_unit"]),
                step=0.01,
                format="%.2f",
                key="pur_cost",
            )
            pur_supplier = st.text_input(
                t("inventory.purchase_supplier"),
                value=pur_row["supplier"] or "",
                key="pur_supplier",
            )
            pur_notes = st.text_area(t("inventory.purchase_notes"), key="pur_notes")
            if st.form_submit_button(t("inventory.purchase_submit"), type="primary"):
                try:
                    result = inv.record_purchase(
                        pur_id,
                        pur_qty,
                        pur_cost,
                        pur_supplier or None,
                        pur_notes or None,
                    )
                    st.success(
                        t(
                            "inventory.purchase_success",
                            old=result["old_stock"],
                            new=result["new_stock"],
                            unit=pur_row["unit"],
                            old_cost=result["old_cost"],
                            new_cost=result["new_cost"],
                        )
                    )
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    # ── Add / Edit / Delete ───────────────────────────────────────────────────

    with tab_manage:
        mode = st.radio(
            "Mode",
            [t("inventory.manage_add"), t("inventory.manage_edit"), t("inventory.manage_delete")],
            horizontal=True,
            key="inv_manage_mode",
            label_visibility="collapsed",
        )

        if mode == t("inventory.manage_add"):
            st.markdown(f"#### {t('inventory.manage_add')}")
            with st.form("add_ingredient_form"):
                name = st.text_input(t("inventory.field.name"))
                c1, c2 = st.columns(2)
                category = c1.selectbox(t("inventory.field.category"), inv.INGREDIENT_CATEGORIES)
                unit = c2.selectbox(t("inventory.field.unit"), inv.STOCK_UNITS)
                supplier = st.text_input(t("inventory.field.supplier"))
                c3, c4, c5 = st.columns(3)
                stock = c3.number_input(t("inventory.field.stock"), min_value=0.0, value=0.0, step=1.0)
                reorder = c4.number_input(t("inventory.field.reorder"), min_value=0.0, value=0.0, step=1.0)
                cost = c5.number_input(t("inventory.field.cost"), min_value=0.0, value=0.0, step=0.01, format="%.2f")
                if st.form_submit_button(t("inventory.btn_create"), type="primary"):
                    if not name.strip():
                        st.error(t("inventory.name_required"))
                    else:
                        inv.create_ingredient(
                            name, category, unit, supplier or None,
                            stock, reorder, cost,
                        )
                        st.success(t("inventory.created", name=name.strip()))
                        st.rerun()

        elif mode == t("inventory.manage_edit"):
            st.markdown(f"#### {t('inventory.manage_edit')}")
            edit_options = {
                r["ingredient_name"]: int(r["ingredient_id"])
                for _, r in inventory_df.iterrows()
            }
            edit_pick = st.selectbox(t("inventory.select_item"), list(edit_options.keys()), key="edit_pick")
            edit_id = edit_options[edit_pick]
            erow = inventory_df[inventory_df["ingredient_id"] == edit_id].iloc[0]

            with st.form("edit_ingredient_form"):
                ename = st.text_input(t("inventory.field.name"), value=erow["ingredient_name"])
                ec1, ec2 = st.columns(2)
                cats = inv.INGREDIENT_CATEGORIES
                cat_idx = cats.index(erow["category"]) if erow["category"] in cats else 0
                ecategory = ec1.selectbox(t("inventory.field.category"), cats, index=cat_idx)
                u_idx = inv.STOCK_UNITS.index(erow["unit"]) if erow["unit"] in inv.STOCK_UNITS else 0
                eunit = ec2.selectbox(t("inventory.field.unit"), inv.STOCK_UNITS, index=u_idx)
                esupplier = st.text_input(t("inventory.field.supplier"), value=erow["supplier"] or "")
                ec3, ec4 = st.columns(2)
                ereorder = ec3.number_input(
                    t("inventory.field.reorder"),
                    min_value=0.0,
                    value=float(erow["reorder_level"]),
                    step=1.0,
                )
                ecost = ec4.number_input(
                    t("inventory.field.cost"),
                    min_value=0.0,
                    value=float(erow["cost_per_unit"]),
                    step=0.01,
                    format="%.2f",
                )
                estock = st.number_input(
                    t("inventory.field.stock"),
                    min_value=0.0,
                    value=float(erow["current_stock"]),
                    step=0.5,
                )
                if st.form_submit_button(t("inventory.btn_save"), type="primary"):
                    if not ename.strip():
                        st.error(t("inventory.name_required"))
                    else:
                        inv.update_ingredient(
                            edit_id, ename.strip(), ecategory, eunit,
                            esupplier or None, ereorder, ecost,
                        )
                        inv.set_stock(edit_id, estock)
                        st.success(t("inventory.saved", name=ename.strip()))
                        st.rerun()

        else:
            st.markdown(f"#### {t('inventory.manage_delete')}")
            del_options = {
                r["ingredient_name"]: int(r["ingredient_id"])
                for _, r in inventory_df.iterrows()
            }
            del_pick = st.selectbox(t("inventory.select_item"), list(del_options.keys()), key="del_pick")
            del_id = del_options[del_pick]

            if "confirm_delete_inv" not in st.session_state:
                st.session_state.confirm_delete_inv = False

            if st.session_state.confirm_delete_inv:
                st.warning(t("inventory.delete_confirm", name=del_pick))
                dc1, dc2 = st.columns(2)
                if dc1.button(t("inventory.btn_delete"), type="primary"):
                    inv.delete_ingredient(del_id)
                    st.session_state.confirm_delete_inv = False
                    st.success(t("inventory.deleted", name=del_pick))
                    st.rerun()
                if dc2.button(t("recipe.edit.cancel")):
                    st.session_state.confirm_delete_inv = False
                    st.rerun()
            elif st.button(t("inventory.btn_delete")):
                st.session_state.confirm_delete_inv = True
                st.rerun()