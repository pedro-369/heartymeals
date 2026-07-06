"""
Import Hearty Meals fichas técnicas (Excel) into SQLite.

Each worksheet is one recipe with columns:
  INGREDIENTE | QTD CRU (g) | PERDA % | QTD COZIDA (g) | PREÇO UNITÁRIO ($/kg) | CUSTO ($)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from database.connection import get_connection, init_db
from locales.food_names import to_english
from services import recipe_repository as repo
from utils.config import BASE_DIR, IMPORTS_DIR

# Fichas paths are defined here so the importer does not depend on optional
# config exports (avoids ImportError when config module is cached or stale).
FICHAS_DIR = BASE_DIR / "FICHAS TECNICAS"
DEFAULT_FICHAS_FILE = FICHAS_DIR / "Fichas Técnicas.xlsx"

SKIP_SHEETS = {"preco de fornecedores"}

SKIP_ROW_KEYWORDS = (
    "custo total",
    "peso total",
    "material",
    "mao de obra",
    "mão de obra",
    "lucro",
    "preco -",
    "preço -",
    "tempo de preparo",
    "tempo de porcionamento",
    "tempo total",
    "quantidade de marmitas",
    "ganho total",
    "salario",
    "salário",
    "preco final",
    "preço final",
    "preco p/",
    "preço p/",
    "preco unitario",
    "fornecedor",
    "data da cotacao",
    "mão de obra -",
    "mao de obra -",
    "lucro total",
    "preco - 10",
    "preço - 10",
)

PACKAGING_KEYWORDS = ("embalagem", "forminhas", "cooking spray", "sacola", "packaging")

COUNT_UNIT_KEYWORDS = ("ovos", "ovo", "egg", "forminhas", "folha de louro")


@dataclass
class ImportIssue:
    sheet: str
    row: int | None
    ingredient: str | None
    reason: str


@dataclass
class ImportResult:
    file_path: str
    recipes_created: int = 0
    recipes_updated: int = 0
    ingredients_created: int = 0
    ingredients_updated: int = 0
    ingredient_lines: int = 0
    skipped_sheets: list[str] = field(default_factory=list)
    issues: list[ImportIssue] = field(default_factory=list)

    @property
    def recipes_imported(self) -> int:
        return self.recipes_created + self.recipes_updated

    def summary_lines(self) -> list[str]:
        lines = [
            f"File: {self.file_path}",
            f"Recipes imported: {self.recipes_imported} "
            f"({self.recipes_created} new, {self.recipes_updated} updated)",
            f"Ingredients: {self.ingredients_created} created, "
            f"{self.ingredients_updated} updated",
            f"Ingredient lines linked: {self.ingredient_lines}",
        ]
        if self.skipped_sheets:
            lines.append(f"Skipped sheets: {', '.join(self.skipped_sheets)}")
        if self.issues:
            lines.append(f"Rows with issues: {len(self.issues)}")
        return lines


def discover_fichas_files() -> list[Path]:
    """Return fichas Excel files in known project locations."""
    candidates: list[Path] = []
    for path in (
        DEFAULT_FICHAS_FILE,
        FICHAS_DIR / "Fichas Tecnicas.xlsx",
    ):
        if path.exists():
            candidates.append(path)
    candidates.extend(sorted(IMPORTS_DIR.glob("*.xlsx")))
    candidates.extend(sorted(FICHAS_DIR.glob("*.xlsx")))

    seen: set[str] = set()
    unique: list[Path] = []
    for p in candidates:
        key = str(p.resolve()).lower()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def normalize_text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_key(value: str) -> str:
    return normalize_text(value).lower()


def infer_category(recipe_name: str) -> str:
    name = normalize_key(recipe_name)
    if any(k in name for k in ("bolo", "brigadeiro", "chocolate", "doce", "snack")):
        return "Snack"
    if "sopa" in name:
        return "Soup"
    if any(k in name for k in ("penne", "arroz", "farofa", "purê", "pure", "couve")):
        return "Carb / Side"
    if any(k in name for k in ("vegan", "tofu")):
        return "Vegan"
    if any(k in name for k in ("vegetar", "legumes")):
        return "Vegetarian"
    if any(k in name for k in (
        "frango", "chicken", "carne", "porco", "pork", "camarao", "shrimp",
        "beef", "stroganoff", "adobo", "shepherd",
    )):
        return "Protein"
    return "Other"


def _looks_numeric_label(label: str) -> bool:
    """True when the cell is a number misread as an ingredient name."""
    cleaned = label.replace(",", ".").strip()
    if not cleaned:
        return True
    try:
        float(cleaned)
        return True
    except ValueError:
        return False


def _is_skip_row(label: str) -> bool:
    low = normalize_key(label)
    if not low or low == "nan":
        return True
    if _looks_numeric_label(low):
        return True
    return any(kw in low for kw in SKIP_ROW_KEYWORDS)


def _is_packaging(label: str) -> bool:
    low = normalize_key(label)
    return any(kw in low for kw in PACKAGING_KEYWORDS)


def _find_header_row(df: pd.DataFrame) -> int | None:
    for i in range(len(df)):
        cell = normalize_key(df.iloc[i, 0])
        if cell == "ingrediente":
            return i
        if cell == "material" and i + 1 < len(df):
            if normalize_key(df.iloc[i + 1, 0]) == "ingrediente":
                return i + 1
    return None


def _map_columns(header: pd.Series) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for idx, raw in enumerate(header):
        col = normalize_key(raw)
        if "ingrediente" in col:
            mapping["name"] = idx
        elif "qtd cru" in col:
            mapping["qty_raw"] = idx
        elif "perda" in col:
            mapping["loss_pct"] = idx
        elif "qtd cozida" in col or "cozida" in col:
            mapping["qty_cooked"] = idx
        elif ("preco" in col or "preço" in col) and ("unit" in col or "/kg" in col or "kg" in col):
            mapping["unit_price"] = idx
        elif "custo" in col and "$" in col:
            mapping["line_cost"] = idx
    return mapping


def _to_float(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _effective_quantity(
    qty_raw: float | None,
    qty_cooked: float | None,
    loss_pct: float | None,
) -> float | None:
    if qty_cooked is not None and qty_cooked > 0:
        return qty_cooked
    if qty_raw is not None and qty_raw > 0:
        loss = loss_pct or 0.0
        return qty_raw * (1.0 - loss)
    return None


def _resolve_unit(ingredient_name: str, quantity: float, unit_price: float | None) -> str:
    low = normalize_key(ingredient_name)
    if any(k in low for k in COUNT_UNIT_KEYWORDS):
        return "each"
    if unit_price is not None and unit_price < 2.0 and quantity <= 30 and quantity == int(quantity):
        return "each"
    return "g"


def _unit_cost(
    quantity: float,
    unit: str,
    unit_price_kg: float | None,
    line_cost: float | None,
) -> float:
    if line_cost is not None and line_cost > 0 and quantity > 0:
        return round(line_cost / quantity, 6)
    if unit_price_kg is not None and unit_price_kg > 0:
        if unit == "g":
            return round(unit_price_kg / 1000.0, 6)
        return round(unit_price_kg, 6)
    return 0.0


def _parse_sheet_metadata(df: pd.DataFrame, sheet_name: str) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "yield_portions": None,
        "yield_grams": None,
        "portion_size_g": None,
        "suggested_sell_price": None,
        "labour_cost": 0.0,
        "packaging_cost": 0.0,
        "prep_minutes": None,
    }

    # Portions from top banner (updated fichas format).
    top_label = normalize_key(df.iloc[0, 0]) if len(df) else ""
    if "quantidade de marmitas" in top_label:
        meta["yield_portions"] = _to_float(df.iloc[0, 1])

    # Batch size hints from sheet name.
    if "1kg" in normalize_key(sheet_name):
        meta["yield_grams"] = 1000.0
        meta["yield_portions"] = meta["yield_portions"] or 1.0

    for i in range(len(df)):
        label = normalize_key(df.iloc[i, 0])
        if not label:
            continue

        if "custo total p/" in label:
            match = re.search(r"(\d+)", label)
            if match:
                meta["yield_portions"] = float(match.group(1))

        if "peso total marmita" in label:
            for j in range(1, df.shape[1]):
                val = _to_float(df.iloc[i, j])
                if val and val > 0:
                    meta["portion_size_g"] = val
                    break

        if label == "material":
            # Footer layout: header row "Material | Mão de Obra | …" then values on next row.
            data_i = i
            col1 = normalize_text(df.iloc[i, 1])
            if col1 and not _looks_numeric_label(col1) and i + 1 < len(df):
                data_i = i + 1

            sell_price = _to_float(df.iloc[data_i, 5]) if df.shape[1] > 5 else None
            if sell_price and sell_price > 0:
                meta["suggested_sell_price"] = round(sell_price, 2)

            labour_total = _to_float(df.iloc[data_i, 1])
            portions = meta["yield_portions"] or 10.0
            if labour_total and labour_total > 0:
                meta["labour_cost"] = round(labour_total / portions, 2)

        if "tempo de preparo" in label:
            prep = _to_float(df.iloc[i, 1])
            if prep:
                meta["prep_minutes"] = int(prep)

    if meta["yield_portions"] is None:
        meta["yield_portions"] = 10.0

    return meta


def _parse_ingredient_rows(
    df: pd.DataFrame,
    header_row: int,
    cols: dict[str, int],
    sheet_name: str,
) -> tuple[list[dict[str, Any]], float, list[ImportIssue]]:
    rows: list[dict[str, Any]] = []
    packaging_total = 0.0
    issues: list[ImportIssue] = []

    name_idx = cols.get("name", 0)
    for i in range(header_row + 1, len(df)):
        label = normalize_text(df.iloc[i, name_idx])
        if _is_skip_row(label):
            continue
        if not label:
            continue

        qty_raw = _to_float(df.iloc[i, cols["qty_raw"]]) if "qty_raw" in cols else None
        qty_cooked = _to_float(df.iloc[i, cols["qty_cooked"]]) if "qty_cooked" in cols else None
        loss_pct = _to_float(df.iloc[i, cols["loss_pct"]]) if "loss_pct" in cols else None
        unit_price = _to_float(df.iloc[i, cols["unit_price"]]) if "unit_price" in cols else None
        line_cost = _to_float(df.iloc[i, cols["line_cost"]]) if "line_cost" in cols else None

        if _is_packaging(label):
            packaging_total += line_cost or 0.0
            continue

        quantity = _effective_quantity(qty_raw, qty_cooked, loss_pct)
        if quantity is None or quantity <= 0:
            issues.append(
                ImportIssue(sheet_name, int(i) + 1, label, "Missing or invalid quantity")
            )
            continue

        unit = _resolve_unit(label, quantity, unit_price)
        cost = _unit_cost(quantity, unit, unit_price, line_cost)

        if cost <= 0 and (line_cost is None or line_cost <= 0):
            issues.append(
                ImportIssue(
                    sheet_name,
                    int(i) + 1,
                    label,
                    "Skipped — no cost data available",
                )
            )
            continue

        rows.append(
            {
                "name": label,
                "quantity": round(quantity, 4),
                "unit": unit,
                "unit_cost": cost,
                "line_cost": line_cost,
                "waste_pct": round((loss_pct or 0.0) * 100, 2) if loss_pct else None,
                "sort_order": len(rows) + 1,
            }
        )

    return _merge_ingredient_lines(rows), packaging_total, issues


def _merge_ingredient_lines(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Combine duplicate ingredient names within one recipe."""
    merged: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = normalize_key(row["name"])
        if key not in merged:
            merged[key] = row.copy()
            continue
        existing = merged[key]
        if existing["unit"] == row["unit"]:
            existing["quantity"] = round(existing["quantity"] + row["quantity"], 4)
        else:
            suffix = f" ({row['unit']})"
            alt_key = key + suffix
            merged[alt_key] = row
    result = list(merged.values())
    for idx, row in enumerate(result, start=1):
        row["sort_order"] = idx
    return result


def parse_recipe_sheet(df: pd.DataFrame, sheet_name: str) -> dict[str, Any] | None:
    """Parse one worksheet into a recipe payload."""
    header_row = _find_header_row(df)
    if header_row is None:
        return None

    cols = _map_columns(df.iloc[header_row])
    if "name" not in cols:
        return None

    meta = _parse_sheet_metadata(df, sheet_name)
    ingredients, packaging_total, issues = _parse_ingredient_rows(
        df, header_row, cols, sheet_name
    )

    if not ingredients:
        return None

    meta["packaging_cost"] = round(packaging_total, 2)

    if meta["yield_grams"] is None:
        cooked_sum = sum(
            r["quantity"] for r in ingredients if r["unit"] == "g"
        )
        if cooked_sum > 0:
            meta["yield_grams"] = round(cooked_sum, 2)

    portions = meta["yield_portions"] or 1.0
    if meta["portion_size_g"] is None and meta["yield_grams"] and portions:
        meta["portion_size_g"] = round(meta["yield_grams"] / portions, 2)

    return {
        "name": normalize_text(sheet_name),
        "category": infer_category(sheet_name),
        "ingredients": ingredients,
        "issues": issues,
        **meta,
    }


def _get_or_create_ingredient_id(
    conn,
    name: str,
    unit: str,
    unit_cost: float,
    stats: ImportResult,
) -> int:
    if _looks_numeric_label(name) or not normalize_text(name):
        raise ValueError(f"Invalid ingredient name: {name!r}")

    key = normalize_key(name)
    row = conn.execute(
        """
        SELECT id FROM ingredients
        WHERE LOWER(TRIM(name_pt)) = ? OR LOWER(TRIM(name)) = ?
        """,
        (key, key),
    ).fetchone()

    purchase_unit = unit if unit in ("g", "kg", "each", "ml", "l") else "g"
    if unit == "each" or _is_packaging(name):
        cost_per_purchase = round(unit_cost, 4)
    elif unit == "g":
        cost_per_purchase = round(unit_cost * 1000, 4)
    elif unit == "ml":
        cost_per_purchase = round(unit_cost * 1000, 4)
    else:
        cost_per_purchase = round(unit_cost, 4)

    en_name = to_english(name) or name

    if row:
        conn.execute(
            """
            UPDATE ingredients SET
                name = ?, name_pt = ?, default_unit = ?, purchase_unit = ?,
                cost_per_purchase = ?, is_active = 1, updated_at = datetime('now')
            WHERE id = ?
            """,
            (en_name, name, unit, purchase_unit, cost_per_purchase, row["id"]),
        )
        stats.ingredients_updated += 1
        return int(row["id"])

    cur = conn.execute(
        """
        INSERT INTO ingredients (name, name_pt, default_unit, purchase_unit, cost_per_purchase)
        VALUES (?, ?, ?, ?, ?)
        """,
        (en_name, name, unit, purchase_unit, cost_per_purchase),
    )
    stats.ingredients_created += 1
    return int(cur.lastrowid)


def _upsert_recipe(conn, payload: dict[str, Any], stats: ImportResult) -> int:
    name = payload["name"]
    key = normalize_key(name)
    row = conn.execute(
        """
        SELECT id FROM recipes
        WHERE LOWER(TRIM(name_pt)) = ? OR LOWER(TRIM(name)) = ?
        """,
        (key, key),
    ).fetchone()

    fields = (
        payload.get("category") or "Other",
        payload.get("yield_grams"),
        payload.get("portion_size_g"),
        payload.get("yield_portions") or 1.0,
        payload.get("suggested_sell_price"),
        payload.get("packaging_cost") or 0.0,
        payload.get("labour_cost") or 0.0,
        payload.get("prep_minutes"),
        f"Imported from fichas técnicas ({payload.get('source_file', '')})",
    )

    en_name = to_english(name) or name

    if row:
        recipe_id = int(row["id"])
        conn.execute(
            """
            UPDATE recipes SET
                name = ?, name_pt = ?, category = ?, yield_grams = ?, portion_size_g = ?,
                yield_portions = ?, suggested_sell_price = ?,
                packaging_cost = ?, labour_cost = ?, prep_minutes = ?,
                notes = ?, is_active = 1, updated_at = datetime('now')
            WHERE id = ?
            """,
            (en_name, name, *fields, recipe_id),
        )
        conn.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        stats.recipes_updated += 1
    else:
        cur = conn.execute(
            """
            INSERT INTO recipes (
                name, name_pt, category, yield_grams, portion_size_g, yield_portions,
                suggested_sell_price, packaging_cost, labour_cost, prep_minutes, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (en_name, name, *fields),
        )
        recipe_id = int(cur.lastrowid)
        stats.recipes_created += 1

    for ing in payload["ingredients"]:
        try:
            ing_id = _get_or_create_ingredient_id(
                conn, ing["name"], ing["unit"], ing["unit_cost"], stats
            )
        except ValueError:
            stats.issues.append(
                ImportIssue(
                    payload.get("name", ""),
                    None,
                    ing.get("name"),
                    "Skipped invalid ingredient name",
                )
            )
            continue
        waste = ing.get("waste_pct")
        conn.execute(
            """
            INSERT INTO recipe_ingredients (
                recipe_id, ingredient_id, quantity, unit, cost_override,
                waste_pct, sort_order
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                recipe_id,
                ing_id,
                ing["quantity"],
                ing["unit"],
                ing["unit_cost"],
                waste,
                ing["sort_order"],
            ),
        )
        stats.ingredient_lines += 1

    return recipe_id


def _refresh_recipe_costs(recipe_ids: list[int]) -> None:
    for recipe_id in recipe_ids:
        try:
            repo.refresh_recipe_cost_cache(recipe_id)
        except Exception:
            pass


def import_fichas_excel(
    file_path: Path | str | None = None,
    *,
    dry_run: bool = False,
) -> ImportResult:
    """
    Import all recipe sheets from a fichas técnicas workbook.

    Args:
        file_path: Path to .xlsx file. Defaults to project fichas file.
        dry_run: Parse only; do not write to database.
    """
    init_db()

    path = Path(file_path) if file_path else DEFAULT_FICHAS_FILE
    if not path.exists():
        available = discover_fichas_files()
        if available:
            path = available[0]
        else:
            raise FileNotFoundError(
                f"No fichas Excel file found. Expected: {DEFAULT_FICHAS_FILE}"
            )

    result = ImportResult(file_path=str(path))
    xl = pd.ExcelFile(path)
    parsed_recipes: list[dict[str, Any]] = []

    for sheet in xl.sheet_names:
        if normalize_key(sheet) in SKIP_SHEETS:
            result.skipped_sheets.append(sheet)
            continue

        df = pd.read_excel(path, sheet_name=sheet, header=None)
        if df.empty:
            result.skipped_sheets.append(sheet)
            result.issues.append(ImportIssue(sheet, None, None, "Empty sheet"))
            continue

        payload = parse_recipe_sheet(df, sheet)
        if payload is None:
            result.skipped_sheets.append(sheet)
            result.issues.append(
                ImportIssue(sheet, None, None, "Could not parse recipe structure")
            )
            continue

        payload["source_file"] = path.name
        result.issues.extend(payload.pop("issues", []))
        parsed_recipes.append(payload)

    if dry_run:
        result.recipes_created = sum(1 for _ in parsed_recipes)
        result.ingredient_lines = sum(len(p["ingredients"]) for p in parsed_recipes)
        return result

    recipe_ids: list[int] = []
    with get_connection() as conn:
        for payload in parsed_recipes:
            try:
                recipe_id = _upsert_recipe(conn, payload, result)
                recipe_ids.append(recipe_id)
            except Exception as exc:
                result.issues.append(
                    ImportIssue(
                        payload["name"],
                        None,
                        None,
                        f"Database error: {exc}",
                    )
                )
        conn.commit()

    _refresh_recipe_costs(recipe_ids)
    return result


def format_import_report(result: ImportResult) -> str:
    """Human-readable import summary."""
    lines = result.summary_lines()
    if result.issues:
        lines.append("")
        lines.append("Issues:")
        for issue in result.issues[:25]:
            loc = f"row {issue.row}" if issue.row else "sheet"
            ing = f" · {issue.ingredient}" if issue.ingredient else ""
            lines.append(f"  - {issue.sheet} ({loc}{ing}): {issue.reason}")
        if len(result.issues) > 25:
            lines.append(f"  ... and {len(result.issues) - 25} more")
    return "\n".join(lines)