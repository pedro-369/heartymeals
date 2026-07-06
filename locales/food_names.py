"""Bilingual display names for recipes and ingredients imported from Portuguese fichas."""

from __future__ import annotations

import math
import re
import unicodedata


def normalize_key(value: str) -> str:
    text = (value or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text.lower()


# Portuguese (or mixed) source name → English display name
FOOD_NAMES_EN: dict[str, str] = {
    # Recipes
    "arroz porção": "Rice Portion",
    "bobo de camarao": "Shrimp Bobó",
    "bolo de cenoura c cobertura": "Carrot Cake with Frosting",
    "bolo de chocolate c recheio": "Chocolate Cake with Filling",
    "brigadeiro tradicional": "Traditional Brigadeiro",
    "carne moída com legumes": "Ground Beef with Vegetables",
    "carne de panela c cenoura 1kg": "Pot Roast with Carrots (1 kg)",
    "couve + laranja porção": "Kale and Orange Portion",
    "farofa porção": "Farofa Portion",
    "feijoada litro": "Feijoada (by the liter)",
    "feijoada marmita": "Feijoada Meal",
    "peito de frango com mostarda e": "Chicken Breast with Mustard",
    "penne ao molho de carne": "Penne with Meat Sauce",
    "penne com molho branco e ca (2)": "Penne with White Sauce",
    "pork adobo porco": "Pork Adobo",
    "shepherd's pie": "Shepherd's Pie",
    "sopa de cenoura c leite de coco": "Carrot Soup with Coconut Milk",
    "stroganoff frango 1kg": "Chicken Stroganoff (1 kg)",
    "strogonoff de peito de frango": "Chicken Breast Stroganoff",
    "tuscan chicken breast": "Tuscan Chicken Breast",
    "att carne de panela com purê": "Pot Roast with Mashed Potatoes",
    "att strogonoff de frango": "Chicken Stroganoff",
    # Ingredients
    "alho": "Garlic",
    "alho em po": "Garlic Powder",
    "arroz jasmine": "Jasmine Rice",
    "azeite": "Olive Oil",
    "açúcar": "Sugar",
    "bacon": "Bacon",
    "barriga de porco": "Pork Belly",
    "basil": "Basil",
    "batata (yellow)": "Yellow Potatoes",
    "batata russet": "Russet Potatoes",
    "brocolis": "Broccoli",
    "brócolis": "Broccoli",
    "brown sugar / golden yellow sugar": "Brown Sugar",
    "cacau black": "Black Cocoa",
    "caixa de bolo": "Cake Box",
    "camarao": "Shrimp",
    "carne moida": "Ground Beef",
    "carne moída (medium)": "Ground Beef (medium)",
    "carne moída de porco": "Ground Pork",
    "cebola": "Onion",
    "cebolinha": "Scallions",
    "cenoura": "Carrot",
    "cilantro": "Cilantro",
    "costelinha": "Ribs",
    "couve": "Kale",
    "couve de bruxelas": "Brussels Sprouts",
    "creme de leite 35%": "Heavy Cream (35%)",
    "creme de leite": "Heavy Cream",
    "crème": "Cream",
    "ervilha congelada": "Frozen Peas",
    "espinafre": "Spinach",
    "eye of round": "Eye of Round Beef",
    "farinha": "Flour",
    "farinha de trigo": "Wheat Flour",
    "farinha de mandioca torrada": "Toasted Cassava Flour",
    "feijão carioca (camil)": "Carioca Beans (Camil)",
    "feijão preto": "Black Beans",
    "fermento": "Baking Powder",
    "folha de loura seca": "Dried Bay Leaf",
    "frozen veggie mix": "Frozen Vegetable Mix",
    "gema de ovo": "Egg Yolk",
    "gengibre": "Ginger",
    "granulado de chocolate": "Chocolate Sprinkles",
    "kit feijoada": "Feijoada Kit",
    "laranja": "Orange",
    "leite": "Milk",
    "leite condensado": "Condensed Milk",
    "leite de coco": "Coconut Milk",
    "leite de coco em lata": "Canned Coconut Milk",
    "limao": "Lime",
    "limão": "Lime",
    "linguiça defumada": "Smoked Sausage",
    "mandioca": "Cassava",
    "manteiga sem sal": "Unsalted Butter",
    "margarina": "Margarine",
    "molho shoyu / soy sauce": "Soy Sauce",
    "molho worcestershire": "Worcestershire Sauce",
    "molho de tomate": "Tomato Sauce",
    "molho de tomate (vidro belgusto)": "Tomato Sauce (Belgusto jar)",
    "mostarda dijon": "Dijon Mustard",
    "mostarda dijon (pasta)": "Dijon Mustard (paste)",
    "mostarda dijon em pasta": "Dijon Mustard Paste",
    "mostarda em grãos": "Whole-Grain Mustard",
    "mushrooms": "Mushrooms",
    "noz moscada": "Nutmeg",
    "oregano": "Oregano",
    "ovos": "Eggs",
    "parmesão": "Parmesan",
    "parsley": "Parsley",
    "pasta de tomate organic kirkland": "Organic Tomato Paste (Kirkland)",
    "pasta de tomate": "Tomato Paste",
    "peito de frango": "Chicken Breast",
    "penne pasta": "Penne Pasta",
    "pimenta do reino": "Black Pepper",
    "pimentoes coloridos": "Bell Peppers",
    "pork belly": "Pork Belly",
    "potato sticks": "Potato Sticks",
    "prato de bolo": "Cake Plate",
    "páprika defumada": "Smoked Paprika",
    "sal": "Salt",
    "sal (kosher)": "Kosher Salt",
    "salsinha": "Parsley",
    "salsão": "Celery",
    "sundried tomatoes": "Sun-Dried Tomatoes",
    "tomate": "Tomato",
    "tomate cereja": "Cherry Tomatoes",
    "tomato paste": "Tomato Paste",
    "vagem": "Green Beans",
    "vagem (congelada)": "Frozen Green Beans",
    "vinagre": "Vinegar",
    "vinho": "Wine",
    "yellow potatoes": "Yellow Potatoes",
    "óleo": "Oil",
}

# Proper Portuguese labels (as stored in fichas / name_pt)
PT_LABEL_OVERRIDES: dict[str, str] = {
    "arroz porção": "Arroz Porção",
    "bobo de camarao": "Bobo de Camarao",
    "bolo de cenoura c cobertura": "Bolo de cenoura c cobertura",
    "bolo de chocolate c recheio": "Bolo de chocolate c recheio",
    "brigadeiro tradicional": "Brigadeiro Tradicional",
    "carne moída com legumes": "Carne Moída com legumes",
    "carne de panela c cenoura 1kg": "Carne de Panela c cenoura 1kg",
    "couve + laranja porção": "Couve + Laranja Porção",
    "farofa porção": "Farofa Porção",
    "feijoada litro": "Feijoada Litro",
    "feijoada marmita": "Feijoada Marmita",
    "peito de frango com mostarda e": "Peito de Frango com mostarda e",
    "penne ao molho de carne": "Penne ao molho de Carne",
    "penne com molho branco e ca (2)": "Penne com molho branco e ca (2)",
    "pork adobo porco": "Pork Adobo Porco",
    "sopa de cenoura c leite de coco": "Sopa de Cenoura c leite de coco",
    "stroganoff frango 1kg": "Stroganoff Frango 1kg",
    "strogonoff de peito de frango": "Strogonoff de Peito de Frango",
    "att carne de panela com purê": "att Carne de Panela com Purê",
    "att strogonoff de frango": "att Strogonoff de Frango",
    "peito de frango": "Peito de Frango",
    "arroz jasmine": "Arroz Jasmine",
    "cebola": "Cebola",
    "brócolis": "Brócolis",
    "creme de leite 35%": "Creme de Leite 35%",
    "feijão carioca (camil)": "Feijão Carioca (Camil)",
    "feijão preto": "Feijão Preto",
    "folha de loura seca": "Folha de Loura Seca",
    "linguiça defumada": "Linguiça defumada",
    "molho de tomate (vidro belgusto)": "Molho de tomate (vidro Belgusto)",
    "pimentoes coloridos": "Pimentoes coloridos",
    "páprika defumada": "Páprika Defumada",
    "carne moída (medium)": "Carne Moída (medium)",
    "carne moída de porco": "Carne Moída de porco",
}

_SMALL_WORDS = {"de", "com", "e", "em", "c", "ao", "a", "o", "+"}


def _capitalize_pt(label: str) -> str:
    if label in PT_LABEL_OVERRIDES:
        return PT_LABEL_OVERRIDES[label]
    words = label.split()
    parts: list[str] = []
    for i, word in enumerate(words):
        if i == 0 or word not in _SMALL_WORDS:
            parts.append(word[:1].upper() + word[1:] if word else word)
        else:
            parts.append(word)
    return " ".join(parts)


def _build_en_to_pt() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for pt_key, en_text in FOOD_NAMES_EN.items():
        mapping[normalize_key(en_text)] = _capitalize_pt(pt_key)
    return mapping


EN_TO_PT: dict[str, str] = _build_en_to_pt()


def safe_str(value: object | None) -> str:
    """Coerce DB/pandas values to a clean string (handles None, NaN, pd.NA)."""
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    try:
        import pandas as pd

        if pd.isna(value):
            return ""
    except Exception:
        pass
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def to_english(name: str | None) -> str:
    """Return English display name for a recipe or ingredient."""
    if not name or not str(name).strip():
        return ""
    raw = str(name).strip()
    key = normalize_key(raw)
    if key in FOOD_NAMES_EN:
        return FOOD_NAMES_EN[key]
    # Accent-insensitive fallback
    plain = _strip_accents(key)
    for src, en in FOOD_NAMES_EN.items():
        if _strip_accents(src) == plain:
            return en
    return raw


def portuguese_from_english(name: str | None) -> str:
    """Look up Portuguese label from an English recipe/ingredient name."""
    key = normalize_key(safe_str(name))
    if not key:
        return ""
    if key in EN_TO_PT:
        return EN_TO_PT[key]
    plain = _strip_accents(key)
    for en_key, pt_label in EN_TO_PT.items():
        if _strip_accents(en_key) == plain:
            return pt_label
    return ""


def to_portuguese(name: str | None, name_pt: str | None = None) -> str:
    """Return Portuguese display name."""
    en = safe_str(name)
    pt = safe_str(name_pt)

    if pt and pt.lower() != en.lower():
        return pt

    if en:
        looked_up = portuguese_from_english(en)
        if looked_up:
            return looked_up

    return pt or en