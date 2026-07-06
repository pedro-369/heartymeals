import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from services.inventory_service import ensure_db, list_inventory, is_junk_ingredient_name

ensure_db()
df = list_inventory()
print(f"Rows: {len(df)}, junk: {sum(df['ingredient_name'].apply(is_junk_ingredient_name))}")
print("\nSample costs:")
for _, r in df.head(12).iterrows():
    print(f"  {r['ingredient_name']:<22} stock={r['current_stock']:>8.2f} {r['unit']:<4} cost=${r['cost_per_unit']:>7.2f}")
print("\nCake / Tomato Paste:")
mask = df["ingredient_name"].str.contains("Cake|Tomato Paste|Parsley|Bay", case=False, na=False)
for _, r in df[mask].iterrows():
    print(f"  {r['ingredient_name']:<30} unit={r['unit']:<4} cost=${r['cost_per_unit']:.2f}")
print(f"\nMax display cost: ${df['cost_per_unit'].max():.2f}")
print(f"Costs over $1.00: {len(df[df['cost_per_unit'] > 1])}")