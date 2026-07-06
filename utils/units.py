"""Unit conversion helpers for recipe costing and scaling."""

from decimal import Decimal

# Base unit aliases normalized to a canonical form.
UNIT_ALIASES: dict[str, str] = {
    "g": "g",
    "gram": "g",
    "grams": "g",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "ml": "ml",
    "milliliter": "ml",
    "milliliters": "ml",
    "l": "l",
    "liter": "l",
    "liters": "l",
    "each": "each",
    "unit": "each",
    "units": "each",
    "ea": "each",
}

# Conversion factors to base units (g for mass, ml for volume).
MASS_TO_GRAMS: dict[str, Decimal] = {
    "g": Decimal("1"),
    "kg": Decimal("1000"),
}

VOLUME_TO_ML: dict[str, Decimal] = {
    "ml": Decimal("1"),
    "l": Decimal("1000"),
}


def normalize_unit(unit: str) -> str:
    """Return the canonical unit name for a given input."""
    key = unit.strip().lower()
    if key not in UNIT_ALIASES:
        raise ValueError(f"Unknown unit: {unit!r}")
    return UNIT_ALIASES[key]


def convert_quantity(
    quantity: float | Decimal,
    from_unit: str,
    to_unit: str,
) -> Decimal:
    """Convert a quantity between compatible units."""
    qty = Decimal(str(quantity))
    src = normalize_unit(from_unit)
    dst = normalize_unit(to_unit)

    if src == dst:
        return qty

    if src in MASS_TO_GRAMS and dst in MASS_TO_GRAMS:
        grams = qty * MASS_TO_GRAMS[src]
        return grams / MASS_TO_GRAMS[dst]

    if src in VOLUME_TO_ML and dst in VOLUME_TO_ML:
        ml = qty * VOLUME_TO_ML[src]
        return ml / VOLUME_TO_ML[dst]

    raise ValueError(f"Cannot convert {src!r} to {dst!r}")