"""Approximate recipe calories from ingredient quantities."""

from __future__ import annotations

import re

import pandas as pd

from locales.food_names import normalize_key, to_english

# kcal per 100 g (cooked weights where fichas use QTD COZIDA)
CALORIES_PER_100G: dict[str, float] = {
    "bacon": 541,
    "baking powder": 53,
    "basil": 23,
    "bell peppers": 26,
    "black beans": 132,
    "black cocoa": 228,
    "black pepper": 251,
    "broccoli": 34,
    "brown sugar": 380,
    "brussels sprouts": 43,
    "cake box": 0,
    "cake plate": 0,
    "canned coconut milk": 197,
    "carioca beans": 127,
    "carioca beans (camil)": 127,
    "carrot": 41,
    "cassava": 160,
    "celery": 14,
    "cherry tomatoes": 18,
    "chicken breast": 165,
    "chocolate sprinkles": 400,
    "cilantro": 23,
    "coconut milk": 197,
    "condensed milk": 321,
    "cream": 340,
    "dijon mustard": 66,
    "dijon mustard (paste)": 66,
    "dijon mustard paste": 66,
    "dried bay leaf": 0,
    "egg yolk": 322,
    "eye of round beef": 170,
    "eye of round": 170,
    "feijoada kit": 0,
    "flour": 364,
    "frozen green beans": 31,
    "frozen peas": 77,
    "frozen vegetable mix": 35,
    "garlic": 149,
    "garlic powder": 331,
    "ginger": 80,
    "green beans": 31,
    "ground beef": 250,
    "ground beef (medium)": 250,
    "ground pork": 263,
    "heavy cream": 340,
    "heavy cream (35%)": 340,
    "jasmine rice": 130,
    "kale": 35,
    "kosher salt": 0,
    "lime": 30,
    "margarine": 717,
    "milk": 42,
    "mushrooms": 22,
    "nutmeg": 525,
    "oil": 884,
    "olive oil": 884,
    "onion": 40,
    "orange": 47,
    "oregano": 265,
    "organic tomato paste": 82,
    "organic tomato paste (kirkland)": 82,
    "parmesan": 431,
    "parsley": 36,
    "penne pasta": 131,
    "pork belly": 518,
    "potato sticks": 520,
    "ribs": 277,
    "russet potatoes": 77,
    "salt": 0,
    "scallions": 32,
    "shrimp": 99,
    "smoked paprika": 282,
    "smoked sausage": 320,
    "soy sauce": 53,
    "spinach": 23,
    "sugar": 387,
    "sun-dried tomatoes": 258,
    "sundried tomatoes": 258,
    "toasted cassava flour": 365,
    "tomato": 18,
    "tomato paste": 82,
    "tomato sauce": 29,
    "tomato sauce (belgusto jar)": 29,
    "unsalted butter": 717,
    "vinegar": 18,
    "wheat flour": 364,
    "whole-grain mustard": 66,
    "wine": 85,
    "worcestershire sauce": 78,
    "yellow potatoes": 77,
}

# kcal per countable item
CALORIES_PER_EACH: dict[str, float] = {
    "egg": 70,
    "eggs": 70,
    "carrot": 30,
    "lime": 20,
    "orange": 62,
    "dried bay leaf": 0,
    "cake box": 0,
    "cake plate": 0,
    "feijoada kit": 0,
}

DEFAULT_CALORIES_PER_100G = 100.0

_ZERO_PATTERN = re.compile(
    r"(cake box|cake plate|feijoada kit|bay leaf|embalagem|forminha|packaging)",
    re.I,
)


def _candidate_keys(ingredient_name: str) -> list[str]:
    raw = normalize_key(ingredient_name)
    en = normalize_key(to_english(ingredient_name))
    keys = []
    for key in (raw, en):
        if key and key not in keys:
            keys.append(key)
    return keys


def lookup_calories_per_100g(ingredient_name: str) -> float | None:
    """Resolve kcal/100g for an ingredient name."""
    if not ingredient_name or not str(ingredient_name).strip():
        return None
    if _ZERO_PATTERN.search(str(ingredient_name)):
        return 0.0

    keys = _candidate_keys(ingredient_name)
    for key in keys:
        if key in CALORIES_PER_100G:
            return CALORIES_PER_100G[key]

    best_val: float | None = None
    best_len = 0
    for key in keys:
        for ref, val in CALORIES_PER_100G.items():
            if ref in key and len(ref) > best_len:
                best_len = len(ref)
                best_val = val
    return best_val


def lookup_calories_per_each(ingredient_name: str) -> float | None:
    if not ingredient_name:
        return None
    if _ZERO_PATTERN.search(str(ingredient_name)):
        return 0.0

    keys = _candidate_keys(ingredient_name)
    for key in keys:
        if key in CALORIES_PER_EACH:
            return CALORIES_PER_EACH[key]

    for key in keys:
        for ref, val in CALORIES_PER_EACH.items():
            if ref in key:
                return val
    return None


def quantity_to_grams(quantity: float, unit: str) -> float | None:
    unit = (unit or "g").strip().lower()
    if unit == "g":
        return quantity
    if unit == "kg":
        return quantity * 1000.0
    if unit == "ml":
        return quantity
    if unit == "l":
        return quantity * 1000.0
    return None


def line_calories(quantity: float, unit: str, ingredient_name: str) -> tuple[float, bool]:
    """
    Estimate kcal for one ingredient line.
    Returns (calories, is_estimated).
    """
    qty = float(quantity or 0)
    if qty <= 0:
        return 0.0, False

    unit_l = (unit or "g").strip().lower()
    if unit_l == "each":
        per_each = lookup_calories_per_each(ingredient_name)
        if per_each is not None:
            return round(qty * per_each, 1), False
        cal100 = lookup_calories_per_100g(ingredient_name)
        if cal100 is not None:
            # Known negligible item (e.g. salt) stored with the wrong unit
            return 0.0, False
        return round(qty * DEFAULT_CALORIES_PER_100G, 1), True

    grams = quantity_to_grams(qty, unit_l)
    if grams is None:
        return 0.0, True

    cal100 = lookup_calories_per_100g(ingredient_name)
    if cal100 is not None:
        return round(grams * cal100 / 100.0, 1), False

    return round(grams * DEFAULT_CALORIES_PER_100G / 100.0, 1), True


def calculate_recipe_calories(
    ingredients_df: pd.DataFrame,
    portions: float,
) -> tuple[float | None, float | None, bool]:
    """
    Sum ingredient calories and divide by portions.
    Returns (total_calories, calories_per_portion, has_estimates).
    """
    if ingredients_df.empty or portions <= 0:
        return None, None, False

    total = 0.0
    matched_lines = 0
    has_estimates = False

    for _, row in ingredients_df.iterrows():
        name = str(row.get("ingredient_name") or "")
        if not name.strip() or name.strip().isdigit():
            continue
        qty = float(row.get("quantity") or 0)
        unit = str(row.get("unit") or "g")
        kcal, estimated = line_calories(qty, unit, name)
        total += kcal
        matched_lines += 1
        has_estimates = has_estimates or estimated

    if matched_lines == 0:
        return None, None, False

    total = round(total, 1)
    per_portion = round(total / portions, 1)
    return total, per_portion, has_estimates


def add_line_calories(ingredients_df: pd.DataFrame) -> pd.DataFrame:
    """Add line_calories column to ingredient lines for display."""
    if ingredients_df.empty:
        out = ingredients_df.copy()
        out["line_calories"] = pd.Series(dtype=float)
        return out

    out = ingredients_df.copy()
    calories: list[float] = []
    for _, row in out.iterrows():
        kcal, _ = line_calories(
            float(row.get("quantity") or 0),
            str(row.get("unit") or "g"),
            str(row.get("ingredient_name") or ""),
        )
        calories.append(kcal)
    out["line_calories"] = calories
    return out