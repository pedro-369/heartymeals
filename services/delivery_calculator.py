"""Ottawa delivery fee estimator for Hearty Meals orders."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Practical Ottawa-area delivery model (CAD)
BASE_FEE = 8.0

OTTAWA_ZONES: dict[str, dict[str, float | str]] = {
    "downtown": {"label": "Downtown / Centretown", "surcharge": 0.0},
    "glebe": {"label": "Glebe / Old Ottawa South", "surcharge": 1.0},
    "westboro": {"label": "Westboro / Hintonburg", "surcharge": 1.5},
    "sandy_hill": {"label": "Sandy Hill / Vanier", "surcharge": 1.5},
    "alta_vista": {"label": "Alta Vista / Riverside", "surcharge": 2.0},
    "nepean": {"label": "Nepean / Bells Corners", "surcharge": 4.0},
    "gloucester": {"label": "Gloucester / South Keys", "surcharge": 4.0},
    "orleans": {"label": "Orleans", "surcharge": 5.0},
    "barrhaven": {"label": "Barrhaven", "surcharge": 6.0},
    "kanata": {"label": "Kanata / Stittsville", "surcharge": 8.0},
    "gatineau": {"label": "Gatineau", "surcharge": 10.0},
    "rockland": {"label": "Rockland / Clarence-Rockland", "surcharge": 12.0},
    "other": {"label": "Other Ottawa area (estimate)", "surcharge": 5.0},
}

# Longest keywords first for address matching
_ZONE_KEYWORDS: list[tuple[str, str]] = [
    ("stittsville", "kanata"),
    ("kanata", "kanata"),
    ("barrhaven", "barrhaven"),
    ("orleans", "orleans"),
    ("orléans", "orleans"),
    ("rockland", "rockland"),
    ("gatineau", "gatineau"),
    ("hull", "gatineau"),
    ("aylmer", "gatineau"),
    ("nepean", "nepean"),
    ("bells corners", "nepean"),
    ("gloucester", "gloucester"),
    ("south keys", "gloucester"),
    ("alta vista", "alta_vista"),
    ("riverside", "alta_vista"),
    ("westboro", "westboro"),
    ("hintonburg", "westboro"),
    ("glebe", "glebe"),
    ("old ottawa south", "glebe"),
    ("sandy hill", "sandy_hill"),
    ("vanier", "sandy_hill"),
    ("centretown", "downtown"),
    ("downtown", "downtown"),
    ("byward", "downtown"),
    ("parliament", "downtown"),
]


@dataclass
class DeliveryQuote:
    zone_key: str
    zone_label: str
    base_fee: float
    zone_surcharge: float
    total_fee: float
    matched_from_address: bool


def _normalize_address(address: str) -> str:
    text = (address or "").strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def detect_zone(address: str) -> str:
    """Guess delivery zone from free-text Ottawa address."""
    norm = _normalize_address(address)
    if not norm:
        return "other"
    for keyword, zone_key in _ZONE_KEYWORDS:
        if keyword in norm:
            return zone_key
    if "ottawa" in norm or "on k" in norm or re.search(r"\bk1[a-z]", norm):
        return "downtown"
    return "other"


def calculate_delivery_fee(
    address: str = "",
    *,
    zone_key: str | None = None,
    custom_fee: float | None = None,
) -> DeliveryQuote:
    """
    Estimate delivery fee for an Ottawa address.
    If custom_fee is set, it overrides the calculated total.
    """
    matched = False
    if zone_key and zone_key in OTTAWA_ZONES:
        key = zone_key
    else:
        key = detect_zone(address)
        matched = bool(address.strip())

    zone = OTTAWA_ZONES[key]
    surcharge = float(zone["surcharge"])
    calculated = round(BASE_FEE + surcharge, 2)
    total = round(custom_fee, 2) if custom_fee is not None else calculated

    return DeliveryQuote(
        zone_key=key,
        zone_label=str(zone["label"]),
        base_fee=BASE_FEE,
        zone_surcharge=surcharge,
        total_fee=total,
        matched_from_address=matched,
    )


def zone_options() -> list[tuple[str, str]]:
    """Return (key, label) pairs for select boxes."""
    return [(k, str(v["label"])) for k, v in OTTAWA_ZONES.items()]