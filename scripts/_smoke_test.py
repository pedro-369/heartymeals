"""Smoke test core services and page imports."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

errors: list[str] = []


def check(label: str, fn) -> None:
    try:
        fn()
        print(f"OK  {label}")
    except Exception as exc:
        errors.append(f"{label}: {exc}")
        print(f"FAIL {label}: {exc}")


def load_page(path: Path) -> None:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


check("database init", lambda: __import__("database.connection", fromlist=["init_db"]).init_db())

from services import inventory_service as inv

check("inventory list", lambda: inv.list_inventory())
check("inventory low stock", lambda: inv.get_low_stock())
check("inventory export", lambda: inv.export_inventory_df())
check("junk cleanup idempotent", lambda: inv.cleanup_junk_ingredients())

from services import orders_service as orders

check("orders dashboard metrics", lambda: orders.get_dashboard_metrics())
check("orders shopping list", lambda: orders.generate_weekly_shopping_list())
check("orders recipe list", lambda: orders.list_recipes_for_order())

from services import recipe_costing as rc
from services.recipe_repository import list_recipes

check("recipe list", lambda: list_recipes())
def _recipe_cost_smoke() -> None:
    recipes = list_recipes()
    if recipes.empty:
        return
    rc.calculate_recipe_cost(int(recipes.iloc[0]["id"]))


check("recipe cost calc", _recipe_cost_smoke)

for page in sorted((ROOT / "pages").glob("*.py")):
    check(f"page compile {page.name}", lambda p=page: load_page(p))

print()
if errors:
    print(f"FAILED: {len(errors)} error(s)")
    for e in errors:
        print(f"  - {e}")
    raise SystemExit(1)

print("All smoke tests passed.")