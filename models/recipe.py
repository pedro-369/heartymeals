"""Recipe and bill-of-materials models."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RecipeIngredient:
    ingredient_id: int
    quantity: float
    unit: str
    sort_order: int = 0
    yield_pct: Optional[float] = None
    waste_pct: Optional[float] = None
    cost_override: Optional[float] = None
    notes: Optional[str] = None
    id: Optional[int] = None


@dataclass
class Recipe:
    name: str
    yield_portions: float = 1.0
    ingredients: list[RecipeIngredient] = field(default_factory=list)
    name_pt: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    portion_size_g: Optional[float] = None
    prep_minutes: Optional[int] = None
    cook_minutes: Optional[int] = None
    packaging_cost: float = 0.0
    labour_cost: float = 0.0
    overhead_cost: float = 0.0
    target_food_cost_pct: Optional[float] = None
    instructions: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool = True
    id: Optional[int] = None