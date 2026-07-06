"""Orders — weekly entry, Ottawa delivery calculator, and shopping list generation."""

from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from locales.food_names import safe_str
from locales.i18n import init_language, pick_localized_name, t
from services import orders_service as orders
from services.delivery_calculator import calculate_delivery_fee, zone_options
from ui.brand import inject_brand_theme, render_page_header
from ui.sidebar import render_app_sidebar
from utils.excel_io import export_dataframe

st.set_page_config(page_title="Orders · HeartyFlow", layout="wide")
init_language()
inject_brand_theme()
orders.ensure_db()
render_app_sidebar()

render_page_header(t("orders.title"), t("orders.caption"))

week_start, week_end = orders.week_bounds()
metrics = orders.get_dashboard_metrics(week_start, week_end)

# ── Week summary metrics ───────────────────────────────────────────────────────

st.caption(t("orders.week_range", start=week_start, end=week_end))
m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric(t("orders.metric.week_orders"), metrics["week_orders"])
m2.metric(t("orders.metric.week_revenue"), f"${metrics['revenue_week']:,.2f}")
m3.metric(t("orders.metric.week_delivery"), metrics["week_delivery_orders"])
m4.metric(t("orders.metric.week_delivery_fees"), f"${metrics['week_delivery_fees']:,.2f}")
m5.metric(t("orders.metric.today"), metrics["today_orders"])
m6.metric(t("orders.metric.pending"), metrics["pending_orders"])
st.divider()

# ── Session state ──────────────────────────────────────────────────────────────

if "order_cart" not in st.session_state:
    st.session_state.order_cart = []
if "weekly_shop_list" not in st.session_state:
    st.session_state.weekly_shop_list = None


def _cart_subtotal() -> float:
    return sum(i["quantity"] * i["unit_price"] for i in st.session_state.order_cart)


def _clear_cart() -> None:
    st.session_state.order_cart = []


tab_weekly, tab_new, tab_shop = st.tabs(
    [t("orders.tab.weekly"), t("orders.tab.new"), t("orders.tab.shopping")]
)

# ══ WEEKLY ORDERS ══════════════════════════════════════════════════════════════

with tab_weekly:
    fc1, fc2, fc3, fc4 = st.columns(4)
    status_choices = {
        t("orders.filter.all"): None,
        t("orders.status.pending"): "draft",
        t("orders.status.confirmed"): "confirmed",
        t("orders.status.delivered"): "delivered",
        t("orders.status.cancelled"): "cancelled",
    }
    status_filter = fc1.selectbox(t("orders.filter.status"), list(status_choices.keys()))
    customer_filter = fc2.text_input(t("orders.filter.customer"), "")
    date_from = fc3.date_input(t("orders.filter.date_from"), value=date.fromisoformat(week_start))
    date_to = fc4.date_input(t("orders.filter.date_to"), value=date.fromisoformat(week_end))
    status_db = status_choices[status_filter]

    df = orders.list_orders(
        status=status_db,
        customer=customer_filter or None,
        date_from=date_from.isoformat(),
        date_to=date_to.isoformat(),
    )

    if df.empty:
        st.info(t("orders.empty"))
    else:
        show = df.copy()
        show["needs_delivery"] = show["needs_delivery"].map(
            lambda x: t("orders.field.delivery_yes") if x else t("orders.field.delivery_no")
        )
        display = show.rename(
            columns={
                "id": t("orders.col.id"),
                "order_date": t("orders.col.date"),
                "delivery_date": t("orders.col.delivery"),
                "customer_name": t("orders.col.customer"),
                "customer_phone": t("orders.col.phone"),
                "needs_delivery": t("orders.col.delivery_flag"),
                "delivery_address": t("orders.col.address"),
                "delivery_fee": t("orders.delivery_fee"),
                "order_type_label": t("orders.col.type"),
                "status_label": t("orders.col.status"),
                "total_amount": t("orders.col.total"),
                "notes": t("orders.field.notes"),
            }
        )
        cols = [
            t("orders.col.id"),
            t("orders.col.date"),
            t("orders.col.delivery"),
            t("orders.col.customer"),
            t("orders.col.phone"),
            t("orders.col.delivery_flag"),
            t("orders.col.address"),
            t("orders.delivery_fee"),
            t("orders.col.type"),
            t("orders.col.status"),
            t("orders.col.total"),
            t("orders.field.notes"),
        ]
        cols = [c for c in cols if c in display.columns]
        st.dataframe(
            display[cols],
            use_container_width=True,
            hide_index=True,
        )

        exp_col, status_col = st.columns([1, 2])
        export_df = orders.export_orders_df(
            status=status_db,
            customer=customer_filter or None,
            date_from=date_from.isoformat(),
            date_to=date_to.isoformat(),
        )
        fname = f"orders_{date_from:%Y%m%d}_{date_to:%Y%m%d}.xlsx"
        path = export_dataframe(export_df, fname)
        exp_col.download_button(
            t("orders.export"),
            data=path.read_bytes(),
            file_name=fname,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

        with status_col:
            st.markdown(f"**{t('orders.update_status')}**")
            sc1, sc2, sc3 = st.columns([2, 1, 1])
            order_opts = {f"#{int(r['id'])} — {r['customer_name']}": int(r["id"]) for _, r in df.iterrows()}
            sel_label = sc1.selectbox(t("orders.select_order"), list(order_opts.keys()))
            new_status_label = sc2.selectbox(
                t("orders.filter.status"),
                [t("orders.status.pending"), t("orders.status.confirmed"), t("orders.status.delivered"), t("orders.status.cancelled")],
                key="status_pick",
            )
            status_map = {
                t("orders.status.pending"): "draft",
                t("orders.status.confirmed"): "confirmed",
                t("orders.status.delivered"): "delivered",
                t("orders.status.cancelled"): "cancelled",
            }
            if sc3.button(t("orders.update_status"), use_container_width=True):
                oid = order_opts[sel_label]
                orders.update_order_status(oid, status_map[new_status_label])
                st.success(
                    t(
                        "orders.status_updated",
                        id=oid,
                        status=new_status_label,
                    )
                )
                st.rerun()

        with st.expander(t("orders.items_title")):
            detail_id = st.selectbox(
                t("orders.select_order"),
                [int(r["id"]) for _, r in df.iterrows()],
                format_func=lambda x: f"#{x}",
                key="detail_order",
            )
            items = orders.get_order_items(detail_id)
            if items.empty:
                st.caption("—")
            else:
                st.dataframe(items, use_container_width=True, hide_index=True)

# ══ NEW ORDER ════════════════════════════════════════════════════════════════

with tab_new:
    st.subheader(t("orders.new.title"))

    left, right = st.columns([1.2, 1])

    with left:
        customer_name = st.text_input(t("orders.field.customer"), key="new_customer")
        phone = st.text_input(t("orders.field.phone"), key="new_phone")
        order_date = st.date_input(t("orders.field.order_date"), value=date.today())
        delivery_date = st.date_input(t("orders.field.delivery_date"), value=date.today())
        order_type = st.selectbox(
            t("orders.field.type"),
            orders.ORDER_TYPES,
            format_func=lambda x: t(f"orders.type.{x}"),
        )
        notes = st.text_area(t("orders.field.notes"), height=70)

        needs_delivery = st.radio(
            t("orders.field.delivery"),
            [True, False],
            format_func=lambda x: t("orders.field.delivery_yes") if x else t("orders.field.delivery_no"),
            horizontal=True,
        )

        delivery_address = ""
        delivery_fee = 0.0
        delivery_zone = None

        if needs_delivery:
            st.markdown(f"##### {t('orders.delivery.title')}")
            delivery_address = st.text_area(
                t("orders.field.delivery_address"),
                placeholder="123 Bank St, Ottawa, ON K1P 5N2",
                height=68,
            )
            st.caption(t("orders.delivery.address_hint"))

            zone_keys = [z[0] for z in zone_options()]
            zone_labels = {k: lbl for k, lbl in zone_options()}
            detected = calculate_delivery_fee(delivery_address)
            zone_index = zone_keys.index(detected.zone_key) if detected.zone_key in zone_keys else 0

            dc1, dc2 = st.columns(2)
            picked_zone = dc1.selectbox(
                t("orders.delivery.zone"),
                zone_keys,
                index=zone_index,
                format_func=lambda k: zone_labels[k],
            )
            use_override = dc2.checkbox(t("orders.delivery.use_override"))

            quote = calculate_delivery_fee(delivery_address, zone_key=picked_zone)
            override_val = st.number_input(
                t("orders.delivery.override"),
                min_value=0.0,
                value=quote.total_fee,
                step=0.5,
                disabled=not use_override,
            )
            final_quote = calculate_delivery_fee(
                delivery_address,
                zone_key=picked_zone,
                custom_fee=override_val if use_override else None,
            )
            delivery_fee = final_quote.total_fee
            delivery_zone = final_quote.zone_key

            st.markdown(
                t(
                    "orders.delivery.quote",
                    zone=final_quote.zone_label,
                    base=final_quote.base_fee,
                    zone_fee=final_quote.zone_surcharge,
                    total=final_quote.total_fee,
                )
            )

    with right:
        st.markdown(f"**{t('orders.cart_title')}**")
        recipes_df = orders.list_recipes_for_order()

        with st.expander(t("orders.add_recipe_item"), expanded=True):
            if recipes_df.empty:
                st.warning("No recipes available.")
            else:
                recipe_labels = {
                    int(r["id"]): pick_localized_name(safe_str(r["name"]), safe_str(r.get("name_pt")))
                    for _, r in recipes_df.iterrows()
                }
                rc1, rc2, rc3 = st.columns([2, 1, 1])
                rid = rc1.selectbox(
                    t("orders.select_recipe"),
                    list(recipe_labels.keys()),
                    format_func=lambda x: recipe_labels[x],
                )
                rrow = recipes_df[recipes_df["id"] == rid].iloc[0]
                qty = rc2.number_input(t("orders.qty"), min_value=1, value=1, step=1, key="add_recipe_qty")
                price = rc3.number_input(
                    t("orders.unit_price"),
                    min_value=0.0,
                    value=float(rrow["sell_price"] or 0),
                    step=0.5,
                    key="add_recipe_price",
                )
                if st.button(t("orders.add_recipe_item"), use_container_width=True, key="btn_add_recipe"):
                    st.session_state.order_cart.append(
                        {
                            "recipe_id": int(rid),
                            "item_name": recipe_labels[int(rid)],
                            "is_custom": False,
                            "quantity": int(qty),
                            "unit_price": float(price),
                            "unit_food_cost": float(rrow.get("cost_per_portion") or 0),
                        }
                    )
                    st.rerun()

        with st.expander(t("orders.add_custom_item")):
            cc1, cc2, cc3 = st.columns([2, 1, 1])
            custom_name = cc1.text_input(t("orders.custom_name"))
            custom_qty = cc2.number_input(t("orders.qty"), min_value=1, value=1, step=1, key="custom_qty")
            custom_price = cc3.number_input(t("orders.unit_price"), min_value=0.0, step=0.5, key="custom_price")
            if st.button(t("orders.add_custom_item"), use_container_width=True, key="btn_add_custom"):
                if custom_name.strip():
                    st.session_state.order_cart.append(
                        {
                            "recipe_id": None,
                            "item_name": custom_name.strip(),
                            "is_custom": True,
                            "quantity": int(custom_qty),
                            "unit_price": float(custom_price),
                            "unit_food_cost": 0.0,
                        }
                    )
                    st.rerun()

        if not st.session_state.order_cart:
            st.info(t("orders.cart_empty"))
        else:
            for idx, item in enumerate(st.session_state.order_cart):
                ic1, ic2 = st.columns([4, 1])
                line_total = item["quantity"] * item["unit_price"]
                ic1.markdown(
                    t(
                        "orders.cart_line",
                        name=item["item_name"],
                        qty=item["quantity"],
                        price=item["unit_price"],
                        total=line_total,
                    )
                )
                if ic2.button(t("orders.remove_item"), key=f"rm_{idx}"):
                    st.session_state.order_cart.pop(idx)
                    st.rerun()

            bc1, bc2 = st.columns(2)
            if bc1.button(t("orders.cart_remove"), use_container_width=True):
                if st.session_state.order_cart:
                    st.session_state.order_cart.pop()
                    st.rerun()
            if bc2.button(t("orders.cart_clear"), use_container_width=True):
                _clear_cart()
                st.rerun()

        items_sub = _cart_subtotal()
        tax = round(items_sub * 0.13, 2)
        total = round(items_sub + (delivery_fee if needs_delivery else 0) + tax, 2)

        st.divider()
        st.metric(t("orders.line_items"), f"${items_sub:,.2f}")
        if needs_delivery:
            st.metric(t("orders.delivery_fee"), f"${delivery_fee:,.2f}")
        st.metric(t("orders.tax"), f"${tax:,.2f}")
        st.metric(t("orders.total"), f"${total:,.2f}")

        if st.button(t("orders.submit"), type="primary", use_container_width=True):
            if not customer_name.strip():
                st.error(t("orders.customer_required"))
            elif not st.session_state.order_cart:
                st.error(t("orders.items_required"))
            elif needs_delivery and not delivery_address.strip():
                st.error(t("orders.address_required"))
            else:
                try:
                    oid = orders.create_order(
                        customer_name.strip(),
                        phone.strip() or None,
                        order_date.isoformat(),
                        delivery_date.isoformat(),
                        order_type,
                        notes or None,
                        st.session_state.order_cart,
                        needs_delivery=needs_delivery,
                        delivery_address=delivery_address.strip() if needs_delivery else None,
                        delivery_fee=delivery_fee if needs_delivery else 0.0,
                        delivery_zone=delivery_zone,
                    )
                    _clear_cart()
                    st.success(t("orders.created", id=oid, total=total))
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

# ══ WEEKLY SHOPPING LIST ═══════════════════════════════════════════════════════

with tab_shop:
    st.subheader(t("orders.shop.title"))
    st.caption(t("orders.shop.caption"))

    if st.button(t("orders.shop.generate"), type="primary"):
        st.session_state.weekly_shop_list = orders.generate_weekly_shopping_list(week_start, week_end)
        st.rerun()

    shop_df = st.session_state.weekly_shop_list

    if shop_df is None:
        shop_df = orders.generate_weekly_shopping_list(week_start, week_end)
        st.session_state.weekly_shop_list = shop_df

    if shop_df is None or shop_df.empty:
        st.info(t("orders.shop.empty"))
    else:
        st.caption(t("orders.shop.edit_hint"))
        editable = shop_df.copy()
        edited = st.data_editor(
            editable,
            use_container_width=True,
            hide_index=True,
            num_rows="dynamic",
            column_config={
                "ingredient_name": st.column_config.TextColumn(
                    t("orders.shop.col.ingredient"), required=True
                ),
                "total_quantity": st.column_config.NumberColumn(
                    t("orders.shop.col.qty"), min_value=0.0, step=1.0, format="%.2f"
                ),
                "unit": st.column_config.TextColumn(t("orders.shop.col.unit")),
                "est_unit_cost": st.column_config.NumberColumn(
                    t("orders.shop.col.unit_cost"), min_value=0.0, format="$%.4f"
                ),
                "est_total_cost": st.column_config.NumberColumn(
                    t("orders.shop.col.total_cost"), min_value=0.0, format="$%.2f"
                ),
            },
            key="weekly_shop_editor",
        )
        st.session_state.weekly_shop_list = edited

        if "est_total_cost" in edited.columns:
            est_sum = float(pd.to_numeric(edited["est_total_cost"], errors="coerce").fillna(0).sum())
            st.metric(t("orders.shop.est_total"), f"${est_sum:,.2f}")

        if st.button(t("orders.shop.add_row")):
            blank = pd.DataFrame(
                [{"ingredient_name": "", "total_quantity": 0.0, "unit": "g", "est_unit_cost": 0.0, "est_total_cost": 0.0}]
            )
            st.session_state.weekly_shop_list = pd.concat([edited, blank], ignore_index=True)
            st.rerun()

        export_ready = edited.copy()
        export_ready = export_ready.rename(
            columns={
                "ingredient_name": t("orders.shop.col.ingredient"),
                "total_quantity": t("orders.shop.col.qty"),
                "unit": t("orders.shop.col.unit"),
                "est_unit_cost": t("orders.shop.col.unit_cost"),
                "est_total_cost": t("orders.shop.col.total_cost"),
            }
        )
        shop_fname = f"weekly_shopping_{week_start}_{week_end}.xlsx"
        shop_path = export_dataframe(export_ready, shop_fname)
        st.caption(t("orders.shop.exported", path=str(shop_path)))
        st.download_button(
            t("orders.shop.export"),
            data=shop_path.read_bytes(),
            file_name=shop_fname,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="download_weekly_shop",
        )