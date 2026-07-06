"""Inventory CRUD, stock adjustments, purchases, and exports."""

from __future__ import annotations

import re
import statistics
from datetime import datetime
from typing import Any

import pandas as pd

from database.connection import get_connection, init_db

_JUNK_NAME_RE = re.compile(r"^[\d.]+$")
_PACKAGING_RE = re.compile(
    r"(cake box|cake plate|embalagem|forminha|packaging|sacola|cooking spray)",
    re.I,
)
_MAX_REASONABLE_PURCHASE_COST = 250.0

INGREDIENT_CATEGORIES = [
    "Produce",
    "Protein",
    "Dairy",
    "Dry Goods",
    "Spices & Seasonings",
    "Packaging",
    "Other",
]

STOCK_UNITS = ["g", "kg", "ml", "l", "each"]

INVENTORY_QUERY = """
    SELECT
        i.id AS ingredient_id,
        i.name AS ingredient_name,
        i.category,
        i.default_unit AS unit,
        COALESCE(s.name, '') AS supplier,
        COALESCE(inv.quantity_on_hand, 0) AS current_stock,
        COALESCE(inv.reorder_point, 0) AS reorder_level,
        CASE
            WHEN inv.unit_cost IS NOT NULL AND inv.unit_cost > 0 THEN inv.unit_cost
            WHEN i.default_unit IN ('g', 'ml') THEN COALESCE(i.cost_per_purchase, 0) / 1000.0
            ELSE COALESCE(i.cost_per_purchase, 0)
        END AS cost_per_unit,
        inv.id AS inventory_id,
        i.preferred_supplier_id AS supplier_id,
        CASE
            WHEN COALESCE(inv.quantity_on_hand, 0) < COALESCE(inv.reorder_point, 0)
            THEN 1 ELSE 0
        END AS is_low_stock
    FROM ingredients i
    LEFT JOIN inventory inv ON inv.ingredient_id = i.id
        AND inv.id = (
            SELECT MIN(i2.id) FROM inventory i2 WHERE i2.ingredient_id = i.id
        )
    LEFT JOIN suppliers s ON s.id = COALESCE(inv.supplier_id, i.preferred_supplier_id)
    WHERE i.is_active = 1
    ORDER BY i.name
"""


def is_junk_ingredient_name(name: str | None) -> bool:
    """True for corrupted numeric-only names from bad imports."""
    text = str(name or "").strip()
    if not text or text.lower() == "nan":
        return True
    return bool(_JUNK_NAME_RE.match(text))


def _is_packaging_name(name: str | None) -> bool:
    return bool(_PACKAGING_RE.search(str(name or "")))


def _median_cost_override(conn, ingredient_id: int) -> float | None:
    rows = conn.execute(
        """
        SELECT cost_override FROM recipe_ingredients
        WHERE ingredient_id = ? AND cost_override IS NOT NULL AND cost_override > 0
        """,
        (ingredient_id,),
    ).fetchall()
    if not rows:
        return None
    return statistics.median(float(r["cost_override"]) for r in rows)


def _display_to_stored_cost(cost: float, unit: str) -> float:
    """Convert per display-unit cost to stored cost_per_purchase."""
    if unit in ("g", "ml"):
        return round(cost * 1000, 2)
    return round(cost, 2)


def _purchase_cost_from_override(median: float, unit: str, name: str) -> float:
    """Derive stored cost_per_purchase from per-line unit cost."""
    if unit == "each" or _is_packaging_name(name):
        return round(median, 2)
    if unit in ("g", "ml"):
        if median >= 0.5:
            return round(median, 2)
        return round(median * 1000, 2)
    return round(median, 2)


def _reference_unit_cost(conn, ingredient_id: int, name: str) -> float | None:
    """Best available per-unit cost for an ingredient, including same-name siblings."""
    median = _median_cost_override(conn, ingredient_id)
    if median is not None and median < 0.5:
        return median

    siblings = conn.execute(
        """
        SELECT id FROM ingredients
        WHERE LOWER(name) = LOWER(?) AND id != ? AND is_active = 1
        """,
        (name, ingredient_id),
    ).fetchall()
    refs: list[float] = []
    for sib in siblings:
        sib_median = _median_cost_override(conn, int(sib["id"]))
        if sib_median is not None and sib_median < 0.5:
            refs.append(sib_median)
    if refs:
        return statistics.median(refs)
    return None


def fix_outlier_recipe_costs() -> int:
    """Correct per-gram overrides that look like whole-package prices."""
    fixed = 0
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT ri.id, ri.ingredient_id, ri.cost_override, ri.unit, i.name
            FROM recipe_ingredients ri
            JOIN ingredients i ON i.id = ri.ingredient_id
            WHERE i.is_active = 1
              AND ri.unit IN ('g', 'ml')
              AND ri.cost_override >= 0.5
              AND ri.quantity <= 50
            """
        ).fetchall()
        for row in rows:
            if _is_packaging_name(row["name"]):
                continue
            ref = _reference_unit_cost(conn, int(row["ingredient_id"]), str(row["name"]))
            if ref is None:
                continue
            conn.execute(
                "UPDATE recipe_ingredients SET cost_override = ? WHERE id = ?",
                (round(ref, 6), row["id"]),
            )
            fixed += 1
        conn.commit()
    return fixed


def fix_packaging_units() -> int:
    """Use 'each' for packaging items stored with weight/volume units."""
    fixed = 0
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, default_unit FROM ingredients WHERE is_active = 1"
        ).fetchall()
        for row in rows:
            if not _is_packaging_name(row["name"]) or row["default_unit"] == "each":
                continue
            ing_id = int(row["id"])
            conn.execute(
                """
                UPDATE ingredients SET
                    default_unit = 'each', purchase_unit = 'each',
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                (ing_id,),
            )
            conn.execute(
                """
                UPDATE inventory SET unit = 'each', updated_at = datetime('now')
                WHERE ingredient_id = ?
                """,
                (ing_id,),
            )
            fixed += 1
        conn.commit()
    return fixed


def fix_ingredient_costs() -> int:
    """Recalculate cost_per_purchase from recipe line unit costs."""
    fixed = 0
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, default_unit, cost_per_purchase FROM ingredients WHERE is_active = 1"
        ).fetchall()
        for row in rows:
            ing_id = int(row["id"])
            name = str(row["name"])
            unit = str(row["default_unit"] or "g")
            median = _median_cost_override(conn, ing_id)
            if median is None:
                continue

            new_cost = _purchase_cost_from_override(median, unit, name)
            if (
                new_cost > _MAX_REASONABLE_PURCHASE_COST
                and not _is_packaging_name(name)
                and unit in ("g", "ml")
                and median < 0.5
            ):
                new_cost = round(median * 1000, 2)

            old = float(row["cost_per_purchase"] or 0)
            if abs(old - new_cost) <= 0.01:
                continue

            conn.execute(
                """
                UPDATE ingredients SET
                    cost_per_purchase = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (new_cost, ing_id),
            )
            display_cost = (
                round(new_cost / 1000, 2) if unit in ("g", "ml") else round(new_cost, 2)
            )
            conn.execute(
                """
                UPDATE inventory SET unit_cost = ?, updated_at = datetime('now')
                WHERE ingredient_id = ? AND (unit_cost IS NULL OR unit_cost = 0)
                """,
                (display_cost, ing_id),
            )
            fixed += 1
        conn.commit()
    return fixed


def cleanup_junk_ingredients() -> int:
    """Deactivate numeric-only ingredient records and remove orphan recipe lines."""
    with get_connection() as conn:
        junk_ids: list[int] = []
        for row in conn.execute("SELECT id, name FROM ingredients WHERE is_active = 1").fetchall():
            if is_junk_ingredient_name(row["name"]):
                junk_ids.append(int(row["id"]))
        if not junk_ids:
            return 0

        placeholders = ",".join("?" * len(junk_ids))
        conn.execute(
            f"DELETE FROM recipe_ingredients WHERE ingredient_id IN ({placeholders})",
            junk_ids,
        )
        conn.execute(
            f"UPDATE ingredients SET is_active = 0, updated_at = datetime('now') "
            f"WHERE id IN ({placeholders})",
            junk_ids,
        )
        conn.commit()
        return len(junk_ids)


def _prepare_inventory_df(df: pd.DataFrame) -> pd.DataFrame:
    """Drop junk names and round quantities/costs for display."""
    if df.empty:
        return df
    out = df[~df["ingredient_name"].apply(is_junk_ingredient_name)].copy()
    for col in ("current_stock", "reorder_level", "cost_per_unit"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0).round(2)
    return out.reset_index(drop=True)


def ensure_db() -> None:
    init_db()
    _ensure_purchases_table()
    cleanup_junk_ingredients()
    fix_outlier_recipe_costs()
    fix_packaging_units()
    fix_ingredient_costs()


def _ensure_purchases_table() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory_purchases (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                ingredient_id   INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
                supplier_id     INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
                quantity        REAL NOT NULL CHECK (quantity > 0),
                unit            TEXT NOT NULL,
                unit_cost       REAL NOT NULL DEFAULT 0,
                total_cost      REAL NOT NULL DEFAULT 0,
                purchased_at    TEXT NOT NULL DEFAULT (datetime('now')),
                notes           TEXT
            )
            """
        )
        conn.commit()


def list_inventory(sort_by: str = "ingredient_name", ascending: bool = True) -> pd.DataFrame:
    """Return full inventory list for display."""
    with get_connection() as conn:
        df = pd.read_sql_query(INVENTORY_QUERY, conn)
    if df.empty:
        return df
    df = _prepare_inventory_df(df)
    if sort_by in df.columns:
        df = df.sort_values(sort_by, ascending=ascending, na_position="last")
    return df.reset_index(drop=True)


def get_low_stock() -> pd.DataFrame:
    """Ingredients at or below reorder level."""
    df = list_inventory()
    if df.empty:
        return df
    return df[df["is_low_stock"] == 1].reset_index(drop=True)


def get_suppliers() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name FROM suppliers WHERE is_active = 1 ORDER BY name"
        ).fetchall()
    return [r["name"] for r in rows]


def _get_or_create_supplier(conn, name: str | None) -> int | None:
    if not name or not str(name).strip():
        return None
    name = str(name).strip()
    row = conn.execute("SELECT id FROM suppliers WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
    if row:
        return int(row["id"])
    cur = conn.execute("INSERT INTO suppliers (name) VALUES (?)", (name,))
    return int(cur.lastrowid)


def _ensure_inventory_row(
    conn,
    ingredient_id: int,
    unit: str,
    *,
    quantity: float = 0.0,
    reorder_level: float = 0.0,
    unit_cost: float = 0.0,
    supplier_id: int | None = None,
) -> int:
    row = conn.execute(
        "SELECT id FROM inventory WHERE ingredient_id = ? ORDER BY id LIMIT 1",
        (ingredient_id,),
    ).fetchone()
    if row:
        inv_id = int(row["id"])
        conn.execute(
            """
            UPDATE inventory SET
                unit = ?, reorder_point = ?, unit_cost = ?,
                supplier_id = COALESCE(?, supplier_id),
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (unit, reorder_level, unit_cost, supplier_id, inv_id),
        )
        return inv_id

    cur = conn.execute(
        """
        INSERT INTO inventory (
            ingredient_id, supplier_id, quantity_on_hand, unit,
            reorder_point, unit_cost
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (ingredient_id, supplier_id, quantity, unit, reorder_level, unit_cost),
    )
    return int(cur.lastrowid)


def create_ingredient(
    name: str,
    category: str,
    unit: str,
    supplier: str | None,
    current_stock: float,
    reorder_level: float,
    cost_per_unit: float,
) -> int:
    """Create ingredient + inventory row."""
    ensure_db()
    with get_connection() as conn:
        supplier_id = _get_or_create_supplier(conn, supplier)
        cur = conn.execute(
            """
            INSERT INTO ingredients (
                name, category, default_unit, purchase_unit,
                cost_per_purchase, preferred_supplier_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                name.strip(),
                category,
                unit,
                unit,
                _display_to_stored_cost(cost_per_unit, unit),
                supplier_id,
            ),
        )
        ingredient_id = int(cur.lastrowid)
        _ensure_inventory_row(
            conn,
            ingredient_id,
            unit,
            quantity=max(current_stock, 0),
            reorder_level=reorder_level,
            unit_cost=round(cost_per_unit, 2),
            supplier_id=supplier_id,
        )
        conn.commit()
    return ingredient_id


def update_ingredient(
    ingredient_id: int,
    name: str,
    category: str,
    unit: str,
    supplier: str | None,
    reorder_level: float,
    cost_per_unit: float,
) -> None:
    ensure_db()
    with get_connection() as conn:
        supplier_id = _get_or_create_supplier(conn, supplier)
        conn.execute(
            """
            UPDATE ingredients SET
                name = ?, category = ?, default_unit = ?, purchase_unit = ?,
                cost_per_purchase = ?, preferred_supplier_id = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                name.strip(),
                category,
                unit,
                unit,
                _display_to_stored_cost(cost_per_unit, unit),
                supplier_id,
                ingredient_id,
            ),
        )
        inv = conn.execute(
            "SELECT id FROM inventory WHERE ingredient_id = ? ORDER BY id LIMIT 1",
            (ingredient_id,),
        ).fetchone()
        if inv:
            conn.execute(
                """
                UPDATE inventory SET
                    unit = ?, reorder_point = ?, unit_cost = ?,
                    supplier_id = COALESCE(?, supplier_id),
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                (unit, reorder_level, round(cost_per_unit, 2), supplier_id, inv["id"]),
            )
        else:
            _ensure_inventory_row(
                conn,
                ingredient_id,
                unit,
                reorder_level=reorder_level,
                unit_cost=round(cost_per_unit, 2),
                supplier_id=supplier_id,
            )
        conn.commit()


def delete_ingredient(ingredient_id: int) -> None:
    """Soft-delete ingredient (keeps recipe history intact)."""
    with get_connection() as conn:
        used = conn.execute(
            "SELECT COUNT(*) AS n FROM recipe_ingredients WHERE ingredient_id = ?",
            (ingredient_id,),
        ).fetchone()
        if used and int(used["n"]) > 0:
            conn.execute(
                "UPDATE ingredients SET is_active = 0, updated_at = datetime('now') WHERE id = ?",
                (ingredient_id,),
            )
        else:
            conn.execute("DELETE FROM inventory WHERE ingredient_id = ?", (ingredient_id,))
            conn.execute("DELETE FROM ingredients WHERE id = ?", (ingredient_id,))
        conn.commit()


def set_stock(ingredient_id: int, quantity: float) -> None:
    """Set absolute stock quantity."""
    quantity = max(0.0, quantity)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, unit FROM inventory WHERE ingredient_id = ? ORDER BY id LIMIT 1",
            (ingredient_id,),
        ).fetchone()
        if row:
            conn.execute(
                """
                UPDATE inventory SET quantity_on_hand = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (quantity, row["id"]),
            )
        else:
            ing = conn.execute(
                "SELECT default_unit FROM ingredients WHERE id = ?", (ingredient_id,)
            ).fetchone()
            if ing:
                _ensure_inventory_row(conn, ingredient_id, ing["default_unit"], quantity=quantity)
        conn.commit()


def adjust_stock(ingredient_id: int, delta: float) -> float:
    """Add or subtract stock; returns new quantity."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, quantity_on_hand FROM inventory WHERE ingredient_id = ? ORDER BY id LIMIT 1",
            (ingredient_id,),
        ).fetchone()
        if not row:
            ing = conn.execute(
                "SELECT default_unit FROM ingredients WHERE id = ?", (ingredient_id,)
            ).fetchone()
            unit = ing["default_unit"] if ing else "g"
            new_qty = max(0.0, delta)
            _ensure_inventory_row(conn, ingredient_id, unit, quantity=new_qty)
            conn.commit()
            return new_qty

        new_qty = max(0.0, float(row["quantity_on_hand"]) + delta)
        conn.execute(
            "UPDATE inventory SET quantity_on_hand = ?, updated_at = datetime('now') WHERE id = ?",
            (new_qty, row["id"]),
        )
        conn.commit()
        return new_qty


def record_purchase(
    ingredient_id: int,
    quantity: float,
    unit_cost: float,
    supplier: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """
    Record a purchase: increase stock and update weighted-average unit cost.
    Returns summary dict with old/new stock and cost.
    """
    if quantity <= 0:
        raise ValueError("Purchase quantity must be positive.")

    ensure_db()
    with get_connection() as conn:
        inv = conn.execute(
            """
            SELECT inv.id, inv.quantity_on_hand, inv.unit_cost, inv.unit
            FROM inventory inv
            WHERE inv.ingredient_id = ?
            ORDER BY inv.id LIMIT 1
            """,
            (ingredient_id,),
        ).fetchone()

        ing = conn.execute(
            "SELECT default_unit, cost_per_purchase FROM ingredients WHERE id = ?",
            (ingredient_id,),
        ).fetchone()
        if not ing:
            raise ValueError("Ingredient not found.")

        unit = inv["unit"] if inv else ing["default_unit"]
        old_qty = float(inv["quantity_on_hand"]) if inv else 0.0
        if inv and inv["unit_cost"]:
            old_cost = float(inv["unit_cost"])
        elif ing["default_unit"] in ("g", "ml"):
            old_cost = float(ing["cost_per_purchase"] or 0) / 1000.0
        else:
            old_cost = float(ing["cost_per_purchase"] or 0)

        new_qty = old_qty + quantity
        if new_qty > 0 and (old_qty > 0 or unit_cost > 0):
            new_cost = ((old_qty * old_cost) + (quantity * unit_cost)) / new_qty
        else:
            new_cost = unit_cost

        new_cost = round(new_cost, 2)
        supplier_id = _get_or_create_supplier(conn, supplier)

        if inv:
            conn.execute(
                """
                UPDATE inventory SET
                    quantity_on_hand = ?, unit_cost = ?,
                    supplier_id = COALESCE(?, supplier_id),
                    last_received = datetime('now'),
                    updated_at = datetime('now')
                WHERE id = ?
                """,
                (new_qty, new_cost, supplier_id, inv["id"]),
            )
        else:
            _ensure_inventory_row(
                conn,
                ingredient_id,
                unit,
                quantity=new_qty,
                unit_cost=new_cost,
                supplier_id=supplier_id,
            )

        conn.execute(
            "UPDATE ingredients SET cost_per_purchase = ?, updated_at = datetime('now') WHERE id = ?",
            (_display_to_stored_cost(new_cost, ing["default_unit"]), ingredient_id),
        )

        total_cost = round(quantity * unit_cost, 2)
        conn.execute(
            """
            INSERT INTO inventory_purchases (
                ingredient_id, supplier_id, quantity, unit, unit_cost, total_cost, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (ingredient_id, supplier_id, quantity, unit, unit_cost, total_cost, notes),
        )
        conn.commit()

    return {
        "old_stock": old_qty,
        "new_stock": new_qty,
        "old_cost": old_cost,
        "new_cost": new_cost,
        "purchase_total": total_cost,
    }


def export_inventory_df() -> pd.DataFrame:
    """Flat export-friendly dataframe."""
    df = list_inventory()
    if df.empty:
        return pd.DataFrame(
            columns=[
                "Ingredient Name",
                "Category",
                "Supplier",
                "Unit",
                "Current Stock",
                "Reorder Level",
                "Cost per Unit",
                "Status",
            ]
        )
    out = df.rename(
        columns={
            "ingredient_name": "Ingredient Name",
            "category": "Category",
            "supplier": "Supplier",
            "unit": "Unit",
            "current_stock": "Current Stock",
            "reorder_level": "Reorder Level",
            "cost_per_unit": "Cost per Unit",
        }
    )
    out["Status"] = out["is_low_stock"].apply(lambda x: "LOW STOCK" if x else "OK")
    return out[
        [
            "Ingredient Name",
            "Category",
            "Supplier",
            "Unit",
            "Current Stock",
            "Reorder Level",
            "Cost per Unit",
            "Status",
        ]
    ]