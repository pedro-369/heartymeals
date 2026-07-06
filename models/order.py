"""Order, customer, menu, and feedback models."""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Menu:
    name: str
    week_start: date
    week_end: Optional[date] = None
    name_pt: Optional[str] = None
    status: str = "draft"
    order_deadline: Optional[date] = None
    notes: Optional[str] = None
    id: Optional[int] = None


@dataclass
class MenuItem:
    menu_id: int
    recipe_id: int
    name: str
    sell_price: float
    name_pt: Optional[str] = None
    food_cost: Optional[float] = None
    total_cost: Optional[float] = None
    gross_margin: Optional[float] = None
    margin_pct: Optional[float] = None
    is_featured: bool = False
    is_active: bool = True
    id: Optional[int] = None


@dataclass
class Customer:
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    locale: str = "en"
    dietary_notes: Optional[str] = None
    id: Optional[int] = None


@dataclass
class OrderItem:
    menu_item_id: int
    quantity: int
    unit_price: float
    unit_food_cost: float = 0.0
    special_request: Optional[str] = None
    id: Optional[int] = None


@dataclass
class Order:
    order_date: date
    items: list[OrderItem] = field(default_factory=list)
    customer_id: Optional[int] = None
    menu_id: Optional[int] = None
    delivery_date: Optional[date] = None
    status: str = "draft"
    subtotal: float = 0.0
    discount_amount: float = 0.0
    tax_rate: float = 0.13
    tax_amount: float = 0.0
    total_amount: float = 0.0
    food_cost_total: float = 0.0
    gross_margin: float = 0.0
    special_notes: Optional[str] = None
    id: Optional[int] = None


@dataclass
class Feedback:
    rating: int
    customer_id: Optional[int] = None
    order_id: Optional[int] = None
    menu_item_id: Optional[int] = None
    recipe_id: Optional[int] = None
    comment: Optional[str] = None
    locale: str = "en"
    would_reorder: Optional[bool] = None
    id: Optional[int] = None