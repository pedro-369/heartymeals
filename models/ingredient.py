"""Ingredient and supplier models."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Supplier:
    name: str
    contact_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    lead_time_days: int = 7
    is_active: bool = True
    id: Optional[int] = None


@dataclass
class Ingredient:
    name: str
    default_unit: str = "g"
    purchase_unit: str = "kg"
    cost_per_purchase: float = 0.0
    category: Optional[str] = None
    name_pt: Optional[str] = None
    preferred_supplier_id: Optional[int] = None
    yield_pct: float = 100.0
    waste_pct: float = 0.0
    allergens: Optional[str] = None
    notes: Optional[str] = None
    is_active: bool = True
    id: Optional[int] = None