import sqlite3
from utils.config import DB_PATH

c = sqlite3.connect(DB_PATH)
for row in c.execute(
    "SELECT id, name, cost_per_purchase, default_unit FROM ingredients "
    "WHERE is_active=1 AND cost_per_purchase > 50 ORDER BY cost_per_purchase DESC"
):
    lines = c.execute(
        "SELECT cost_override, quantity, unit FROM recipe_ingredients WHERE ingredient_id=?",
        (row[0],),
    ).fetchall()
    print(row, lines[:3])