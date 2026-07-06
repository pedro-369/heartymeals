import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from database.connection import get_connection, init_db
from services.inventory_service import list_inventory, is_junk_ingredient_name

init_db()

with get_connection() as conn:
    for iid in [77]:
        ri = conn.execute(
            """
            SELECT r.name, ri.quantity, ri.unit, ri.cost_override
            FROM recipe_ingredients ri
            JOIN recipes r ON r.id = ri.recipe_id
            WHERE ri.ingredient_id = ?
            """,
            (iid,),
        ).fetchall()
        print("id 77 recipes:", [dict(x) for x in ri])

    for name in ["Cake Box", "Cake Plate", "Tomato Paste", "Parsley", "Dried Bay Leaf"]:
        rows = conn.execute(
            """
            SELECT i.id, i.name, i.default_unit, i.cost_per_purchase,
                   inv.unit_cost, inv.quantity_on_hand
            FROM ingredients i
            LEFT JOIN inventory inv ON inv.ingredient_id = i.id
            WHERE i.name = ? AND i.is_active = 1
            """,
            (name,),
        ).fetchall()
        print(f"\n{name}: {len(rows)} active")
        for r in rows:
            print(dict(r))
            ri = conn.execute(
                """
                SELECT cost_override, quantity, unit FROM recipe_ingredients
                WHERE ingredient_id = ? LIMIT 5
                """,
                (r["id"],),
            ).fetchall()
            print("  recipe lines:", [dict(x) for x in ri])

df = list_inventory()
print("\n--- Summary ---")
print(f"Rows: {len(df)}, junk: {sum(df['ingredient_name'].apply(is_junk_ingredient_name))}")
high = df[df["cost_per_unit"] > 100]
print(f"Costs > 100: {len(high)}")
for _, r in high.iterrows():
    print(f"  {r['ingredient_name']}: ${r['cost_per_unit']:.2f}/{r['unit']}")