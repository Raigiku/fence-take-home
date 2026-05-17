"""Facility protocol — the interface all facility implementations must satisfy."""

from decimal import Decimal
from typing import Any, Protocol

from lib.facilities.models import ParsedAsset


class Facility(Protocol):
    """A facility that knows how to parse assets, check eligibility,
    and compute effective rates for its specific asset class.

    Each facility implementation encapsulates its own parsing rules,
    eligibility criteria, and calculation logic — no config-driven
    indirection, no generic engines.
    """

    id: str
    name: str
    threshold: Decimal
    breach_consequence: str

    def parse_asset(self, raw: dict[str, Any]) -> ParsedAsset:
        """Parse a raw originator asset dict into a normalized ParsedAsset."""
        ...

    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]:
        """Check whether a parsed asset meets this facility's eligibility criteria.

        Returns (is_eligible, reasons). If eligible, reasons is empty.
        """
        ...

    def calculate_rate(self, assets: list[ParsedAsset]) -> Decimal:
        """Compute the effective rate for a list of eligible assets.

        Returns the rate in decimal (0–1) scale as a Decimal,
        rounded to 4 decimal places.
        """
        ...