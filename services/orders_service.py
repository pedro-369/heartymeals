"""Orders and special requests — CRUD, pricing, dashboard, export."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd

from database.connection import get_connection, init_db

ORDER_TYPES = ("regular", "special")

# DB status values mapped to user-facing labels
STATUS_DB = ("draft", "confirmed", "delivered", "cancelled")
STATUS_LABELS = {
    "draft": "Pending",
    "confirmed": "Confirmed",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}
STATUS_FROM_LABEL = {v: k for k, v in STATUS_LABELS.items()}

ORDERS_LIST_QUERY = """
    SELECT
        o.id,
        o.order_date,
        o.delivery_date,
        o.status,
        COALESCE(o.order_type, 'regular') AS order_type,
        c.name AS customer_name,
        COALESCE(c.phone, '') AS customer_phone,
        COALESCE(c.email, '') AS customer_email,
        COALESCE(c.phone, c.email, '') AS customer_contact,
        COALESCE(o.needs_delivery, 0) AS needs_delivery,
        COALESCE(o.delivery_address, '') AS delivery_address,
        COALESCE(o.delivery_fee, 0) AS delivery_fee,
        COALESCE(o.delivery_zone, '') AS delivery_zone,
        o.subtotal,
        o.tax_amount,
        o.total_amount,
        o.special_notes AS notes,
        o.customer_id
    FROM orders o
    LEFT JOIN customers c ON c.id = o.customer_id
    WHERE 1=1
"""


def ensure_db() -> None:
    init_db()
    _migrate_schema()


def _migrate_schema() -> None:
    with get_connection() as conn:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(orders)").fetchall()}
        if "order_type" not in cols:
            try:
                conn.execute(
                    "ALTER TABLE orders ADD COLUMN order_type TEXT NOT NULL DEFAULT 'regular'"
                )
            except Exception:
                pass
        for col_sql in (
            "ALTER TABLE orders ADD COLUMN needs_delivery INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE orders ADD COLUMN delivery_address TEXT",
            "ALTER TABLE orders ADD COLUMN delivery_fee REAL NOT NULL DEFAULT 0.0",
            "ALTER TABLE orders ADD COLUMN delivery_zone TEXT",
        ):
            try:
                conn.execute(col_sql)
            except Exception:
                pass

        item_cols = {row[1] for row in conn.execute("PRAGMA table_info(order_items)").fetchall()}
        if "recipe_id" not in item_cols:
            _ORDER_ITEMS_DDL = """
                CREATE TABLE order_items_new (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id        INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                    menu_item_id    INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
                    recipe_id       INTEGER REFERENCES recipes(id) ON DELETE SET NULL,
                    item_name       TEXT NOT NULL DEFAULT '',
                    is_custom       INTEGER NOT NULL DEFAULT 0,
                    quantity        INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
                    unit_price      REAL NOT NULL CHECK (unit_price >= 0),
                    unit_food_cost  REAL NOT NULL DEFAULT 0.0,
                    line_subtotal   REAL NOT NULL DEFAULT 0.0,
                    line_food_cost  REAL NOT NULL DEFAULT 0.0,
                    line_margin     REAL NOT NULL DEFAULT 0.0,
                    special_request TEXT,
                    notes           TEXT
                )
            """
            conn.execute("PRAGMA foreign_keys=OFF")
            conn.execute(_ORDER_ITEMS_DDL)
            try:
                count = conn.execute("SELECT COUNT(*) AS n FROM order_items").fetchone()["n"]
            except Exception:
                count = 0
            if count:
                conn.execute(
                    """
                    INSERT INTO order_items_new (
                        id, order_id, menu_item_id, recipe_id, item_name, is_custom,
                        quantity, unit_price, unit_food_cost, line_subtotal,
                        line_food_cost, line_margin, special_request, notes
                    )
                    SELECT
                        oi.id, oi.order_id, oi.menu_item_id, mi.recipe_id,
                        COALESCE(mi.name, 'Item'), 0,
                        oi.quantity, oi.unit_price, oi.unit_food_cost, oi.line_subtotal,
                        oi.line_food_cost, oi.line_margin, oi.special_request, oi.notes
                    FROM order_items oi
                    LEFT JOIN menu_items mi ON mi.id = oi.menu_item_id
                    """
                )
            conn.execute("DROP TABLE IF EXISTS order_items")
            conn.execute("ALTER TABLE order_items_new RENAME TO order_items")
            conn.execute("PRAGMA foreign_keys=ON")
        conn.commit()


def week_bounds(reference: date | None = None) -> tuple[str, str]:
    """Monday–Sunday ISO dates for the week containing reference (default today)."""
    ref = reference or date.today()
    start = ref - timedelta(days=ref.weekday())
    end = start + timedelta(days=6)
    return start.isoformat(), end.isoformat()


def _get_or_create_customer(
    conn,
    name: str,
    phone: str | None = None,
    email: str | None = None,
) -> int:
    name = name.strip()
    phone = (phone or "").strip() or None
    email = (email or "").strip() or None
    row = conn.execute(
        "SELECT id FROM customers WHERE LOWER(TRIM(name)) = LOWER(?)",
        (name,),
    ).fetchone()
    if row:
        cid = int(row["id"])
        if phone:
            conn.execute(
                "UPDATE customers SET phone = ?, updated_at = datetime('now') WHERE id = ?",
                (phone, cid),
            )
        if email:
            conn.execute(
                "UPDATE customers SET email = ?, updated_at = datetime('now') WHERE id = ?",
                (email, cid),
            )
        return cid

    cur = conn.execute(
        "INSERT INTO customers (name, email, phone) VALUES (?, ?, ?)",
        (name, email, phone),
    )
    return int(cur.lastrowid)


def list_recipes_for_order() -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql_query(
            """
            SELECT
                id, name, name_pt,
                COALESCE(suggested_sell_price, 0) AS sell_price,
                COALESCE(cached_cost_per_portion, 0) AS cost_per_portion
            FROM recipes WHERE is_active = 1 ORDER BY name
            """,
            conn,
        )


def get_dashboard_metrics(week_start: str | None = None, week_end: str | None = None) -> dict[str, Any]:
    today = date.today().isoformat()
    if not week_start or not week_end:
        week_start, week_end = week_bounds()
    with get_connection() as conn:
        today_orders = conn.execute(
            """
            SELECT COUNT(*) AS n FROM orders
            WHERE delivery_date = ? OR order_date = ?
            """,
            (today, today),
        ).fetchone()["n"]
        pending = conn.execute(
            "SELECT COUNT(*) AS n FROM orders WHERE status = 'draft'"
        ).fetchone()["n"]
        rev_today = conn.execute(
            """
            SELECT COALESCE(SUM(total_amount), 0) AS s FROM orders
            WHERE status NOT IN ('cancelled')
              AND (order_date = ? OR delivery_date = ?)
            """,
            (today, today),
        ).fetchone()["s"]
        week_row = conn.execute(
            """
            SELECT
                COUNT(*) AS order_count,
                COALESCE(SUM(total_amount), 0) AS revenue,
                COALESCE(SUM(CASE WHEN needs_delivery = 1 THEN 1 ELSE 0 END), 0) AS delivery_count,
                COALESCE(SUM(CASE WHEN needs_delivery = 1 THEN delivery_fee ELSE 0 END), 0) AS delivery_fees
            FROM orders
            WHERE status NOT IN ('cancelled')
              AND order_date >= ? AND order_date <= ?
            """,
            (week_start, week_end),
        ).fetchone()
    return {
        "today_orders": int(today_orders),
        "pending_orders": int(pending),
        "revenue_today": float(rev_today),
        "revenue_week": float(week_row["revenue"]),
        "week_orders": int(week_row["order_count"]),
        "week_delivery_orders": int(week_row["delivery_count"]),
        "week_delivery_fees": float(week_row["delivery_fees"]),
        "week_start": week_start,
        "week_end": week_end,
    }


def list_orders(
    *,
    status: str | None = None,
    customer: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> pd.DataFrame:
    sql = ORDERS_LIST_QUERY
    params: list[Any] = []
    if status:
        sql += " AND o.status = ?"
        params.append(status)
    if customer:
        sql += " AND LOWER(c.name) LIKE LOWER(?)"
        params.append(f"%{customer}%")
    if date_from:
        sql += " AND o.order_date >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND o.order_date <= ?"
        params.append(date_to)
    sql += " ORDER BY o.delivery_date DESC, o.id DESC"
    with get_connection() as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    if not df.empty:
        df["status_label"] = df["status"].map(STATUS_LABELS).fillna(df["status"])
        df["order_type_label"] = df["order_type"].str.capitalize()
    return df


def get_order_items(order_id: int) -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql_query(
            """
            SELECT item_name, quantity, unit_price, line_subtotal, is_custom
            FROM order_items WHERE order_id = ? ORDER BY id
            """,
            conn,
            params=(order_id,),
        )


def list_customer_names() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT name FROM customers WHERE is_active = 1 ORDER BY name"
        ).fetchall()
    return [r["name"] for r in rows]


def create_order(
    customer_name: str,
    phone: str | None,
    order_date: str,
    delivery_date: str | None,
    order_type: str,
    notes: str | None,
    items: list[dict[str, Any]],
    *,
    needs_delivery: bool = False,
    delivery_address: str | None = None,
    delivery_fee: float = 0.0,
    delivery_zone: str | None = None,
    tax_rate: float = 0.13,
    customer_contact: str | None = None,
) -> int:
    """Create an order. customer_contact is a legacy alias for phone."""
    if not customer_name.strip():
        raise ValueError("Customer name is required.")
    if not items:
        raise ValueError("Add at least one item to the order.")
    if needs_delivery and not (delivery_address or "").strip():
        raise ValueError("Delivery address is required for delivery orders.")
    if order_type not in ORDER_TYPES:
        order_type = "regular"

    ensure_db()
    items_subtotal = 0.0
    for item in items:
        qty = int(item["quantity"])
        price = float(item["unit_price"])
        items_subtotal += round(qty * price, 2)

    delivery_fee = round(float(delivery_fee), 2) if needs_delivery else 0.0
    subtotal = round(items_subtotal + delivery_fee, 2)
    tax_amount = round(items_subtotal * tax_rate, 2)
    total = round(items_subtotal + delivery_fee + tax_amount, 2)

    phone_value = (phone or customer_contact or "").strip() or None

    with get_connection() as conn:
        customer_id = _get_or_create_customer(conn, customer_name, phone=phone_value)
        cur = conn.execute(
            """
            INSERT INTO orders (
                customer_id, order_date, delivery_date, status, order_type,
                needs_delivery, delivery_address, delivery_fee, delivery_zone,
                subtotal, tax_rate, tax_amount, total_amount, special_notes
            ) VALUES (?, ?, ?, 'draft', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                order_date,
                delivery_date or order_date,
                order_type,
                1 if needs_delivery else 0,
                delivery_address if needs_delivery else None,
                delivery_fee,
                delivery_zone,
                subtotal,
                tax_rate,
                tax_amount,
                total,
                notes,
            ),
        )
        order_id = int(cur.lastrowid)

        for item in items:
            qty = int(item["quantity"])
            unit_price = float(item["unit_price"])
            unit_food_cost = float(item.get("unit_food_cost") or 0)
            line_sub = round(qty * unit_price, 2)
            line_food = round(qty * unit_food_cost, 2)
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, recipe_id, item_name, is_custom,
                    quantity, unit_price, unit_food_cost,
                    line_subtotal, line_food_cost, line_margin
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item.get("recipe_id"),
                    item["item_name"],
                    1 if item.get("is_custom") else 0,
                    qty,
                    unit_price,
                    unit_food_cost,
                    line_sub,
                    line_food,
                    round(line_sub - line_food, 2),
                ),
            )
        conn.commit()
    return order_id


def update_order_status(order_id: int, status: str) -> None:
    if status not in STATUS_DB:
        raise ValueError(f"Invalid status: {status}")
    with get_connection() as conn:
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (status, order_id),
        )
        conn.commit()


def generate_weekly_shopping_list(
    week_start: str | None = None,
    week_end: str | None = None,
) -> pd.DataFrame:
    """
    Aggregate ingredient quantities from recipe-based order lines for the week.
    Each ordered meal counts as one recipe portion.
    """
    from services.recipe_costing import compute_portions, scale_ingredients
    from services import recipe_repository as recipe_repo

    if not week_start or not week_end:
        week_start, week_end = week_bounds()

    ensure_db()
    with get_connection() as conn:
        lines = conn.execute(
            """
            SELECT oi.recipe_id, oi.item_name, SUM(oi.quantity) AS order_qty
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            WHERE o.status NOT IN ('cancelled')
              AND o.order_date >= ? AND o.order_date <= ?
              AND oi.recipe_id IS NOT NULL
            GROUP BY oi.recipe_id, oi.item_name
            """,
            (week_start, week_end),
        ).fetchall()

    if not lines:
        return pd.DataFrame(
            columns=[
                "ingredient_name",
                "total_quantity",
                "unit",
                "est_unit_cost",
                "est_total_cost",
            ]
        )

    with get_connection() as conn:
        inv_df = pd.read_sql_query(
            """
            SELECT
                i.name AS ingredient_name,
                i.default_unit AS unit,
                COALESCE(inv.unit_cost, i.cost_per_purchase, 0) AS est_unit_cost
            FROM ingredients i
            LEFT JOIN inventory inv ON inv.ingredient_id = i.id
                AND inv.id = (
                    SELECT MIN(i2.id) FROM inventory i2 WHERE i2.ingredient_id = i.id
                )
            WHERE i.is_active = 1
            """,
            conn,
        )

    # Build cost lookup (case-insensitive)
    cost_lookup: dict[str, tuple[str, float]] = {}
    if not inv_df.empty:
        for _, row in inv_df.iterrows():
            key = str(row["ingredient_name"]).strip().lower()
            cost_lookup[key] = (str(row["unit"]), float(row["est_unit_cost"] or 0))

    aggregated: dict[tuple[str, str], float] = {}

    for row in lines:
        recipe_id = int(row["recipe_id"])
        order_qty = float(row["order_qty"])
        recipe = recipe_repo.get_recipe(recipe_id)
        if not recipe:
            continue
        ingredients = recipe_repo.get_recipe_ingredients(recipe_id)
        if ingredients.empty:
            continue

        batch_portions = compute_portions(
            recipe.get("yield_grams"),
            recipe.get("portion_size_g"),
            recipe.get("yield_portions") or 1.0,
        )
        if batch_portions <= 0:
            continue

        scaled = scale_ingredients(ingredients, batch_portions, order_qty)
        for _, ing in scaled.iterrows():
            name = str(ing["ingredient_name"]).strip()
            if not name or name.isdigit():
                continue
            unit = str(ing["unit"] or "g").strip()
            qty = float(ing["quantity"] or 0)
            if qty <= 0:
                continue
            key = (name, unit)
            aggregated[key] = aggregated.get(key, 0.0) + qty

    rows_out: list[dict[str, Any]] = []
    for (name, unit), qty in sorted(aggregated.items(), key=lambda x: x[0][0].lower()):
        lookup = cost_lookup.get(name.lower(), (unit, 0.0))
        est_unit = lookup[1]
        rows_out.append(
            {
                "ingredient_name": name,
                "total_quantity": round(qty, 2),
                "unit": unit,
                "est_unit_cost": round(est_unit, 4),
                "est_total_cost": round(qty * est_unit, 2),
            }
        )

    return pd.DataFrame(rows_out)


def export_orders_df(
    *,
    status: str | None = None,
    customer: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> pd.DataFrame:
    df = list_orders(
        status=status, customer=customer, date_from=date_from, date_to=date_to
    )
    if df.empty:
        return pd.DataFrame(
            columns=[
                "Order ID",
                "Order Date",
                "Delivery Date",
                "Customer",
                "Contact",
                "Type",
                "Status",
                "Subtotal",
                "Tax",
                "Total",
                "Notes",
            ]
        )
    out = df.rename(
        columns={
            "id": "Order ID",
            "order_date": "Order Date",
            "delivery_date": "Delivery Date",
            "customer_name": "Customer",
            "customer_phone": "Phone",
            "customer_contact": "Contact",
            "needs_delivery": "Delivery",
            "delivery_address": "Address",
            "delivery_fee": "Delivery Fee",
            "order_type_label": "Type",
            "status_label": "Status",
            "subtotal": "Subtotal",
            "tax_amount": "Tax",
            "total_amount": "Total",
            "notes": "Notes",
        }
    )
    if not out.empty and "Delivery" in out.columns:
        out["Delivery"] = out["Delivery"].map({1: "Yes", 0: "No", True: "Yes", False: "No"})
    cols = [
        "Order ID",
        "Order Date",
        "Delivery Date",
        "Customer",
        "Phone",
        "Delivery",
        "Address",
        "Delivery Fee",
        "Type",
        "Status",
        "Subtotal",
        "Tax",
        "Total",
        "Notes",
    ]
    return out[[c for c in cols if c in out.columns]]