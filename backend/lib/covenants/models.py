"""Covenant report models matching the OpenAPI spec."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from lib.facilities.models import ExcludedAsset


class CovenantStatus(str, Enum):
    COMPLIANT = "COMPLIANT"
    BREACH = "BREACH"


@dataclass(frozen=True)
class CovenantSummary:
    """Summary counts for a covenant report."""

    total_assets_evaluated: int
    assets_included: int
    assets_excluded: int


@dataclass(frozen=True)
class AnchorReceipt:
    """Receipt from on-chain anchoring, proving a covenant was published."""

    tx_hash: str
    block_number: int
    on_chain_hash: str  # hex-encoded SHA-256 hash
    on_chain_rate: Decimal  # effective rate stored on-chain (percentage, e.g. Decimal("19.85"))


@dataclass(frozen=True)
class OnChainCovenant:
    """Covenant data read directly from the smart contract.

    Represents the on-chain truth — what the blockchain actually stores
    for a given facility, as opposed to what was submitted.
    """

    rate: Decimal  # effective rate (percentage, e.g. Decimal("19.85"))
    report_hash: str  # hex-encoded SHA-256 hash
    timestamp: int  # Unix timestamp (block.timestamp)


@dataclass(frozen=True)
class CovenantReport:
    """Full covenant report produced by the calculation pipeline."""

    id: str
    facility_id: str
    computed_at: datetime
    effective_rate: Decimal
    status: CovenantStatus
    threshold: Decimal
    breach_consequence: str
    summary: CovenantSummary
    included_assets: list[str] = field(default_factory=list)
    excluded_assets: list[ExcludedAsset] = field(default_factory=list)
    raw_portfolio: list[dict[str, Any]] = field(default_factory=list)
    anchor_receipt: AnchorReceipt | None = None