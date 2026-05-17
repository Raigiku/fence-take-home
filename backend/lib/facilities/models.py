"""Facility data models."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ParsedAsset:
    """An asset that has been parsed from raw originator data.

    Attributes:
        external_id: The asset's unique identifier from the originator.
        status: Normalized status value (lowercased).
        is_eligible: Whether the originator marked this asset as eligible.
        outstanding_amount: The outstanding principal/advance amount.
        amount: The total original amount of the asset.
        proprietary_data: Facility-specific fields needed for calculations.
            Keys vary by facility (e.g. interest_rate_percentage for A,
            total_fee_amount/created_at/due_date for B, etc.).
            Monetary/rate values are stored as Decimal for precision.
    """

    external_id: str
    status: str | None
    is_eligible: bool | None
    outstanding_amount: Decimal | None
    amount: Decimal | None
    proprietary_data: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExcludedAsset:
    """An asset that was excluded from the calculation with reasons."""

    external_id: str
    reasons: list[str] = field(default_factory=list)