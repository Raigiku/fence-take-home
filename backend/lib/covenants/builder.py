"""Covenant report builder.

Builds a CovenantReport from already-parsed assets and a facility.
Parsing and eligibility filtering live in lib.facilities.pipeline.
"""

from datetime import datetime, timezone
from decimal import Decimal
import uuid

from lib.covenants.models import (
    CovenantReport,
    CovenantStatus,
    CovenantSummary,
)
from lib.facilities.facility import Facility
from lib.facilities.models import ExcludedAsset, ParsedAsset


def build_report(
    facility: Facility,
    raw_assets: list[dict],
    parsed_assets: list[ParsedAsset],
    excluded_assets: list[ExcludedAsset],
) -> CovenantReport:
    """Build a covenant report from already-parsed and filtered assets.

    Args:
        facility: The facility implementation.
        raw_assets: The original raw asset dicts (for audit trail).
        parsed_assets: Assets that passed eligibility checks.
        excluded_assets: Assets that failed eligibility with reasons.

    Returns:
        A complete CovenantReport.
    """
    # Calculate effective rate using the facility's own method
    if not parsed_assets:
        effective_rate = Decimal("0")
        # No eligible assets means the covenant is breached — there is
        # nothing to measure compliance against, so we conservatively
        # treat it as a breach rather than spuriously "compliant".
        status = CovenantStatus.BREACH
    else:
        effective_rate = facility.calculate_rate(parsed_assets)
        status = (
            CovenantStatus.COMPLIANT
            if effective_rate < facility.threshold
            else CovenantStatus.BREACH
        )

    # Build summary
    total_evaluated = len(parsed_assets) + len(excluded_assets)
    summary = CovenantSummary(
        total_assets_evaluated=total_evaluated,
        assets_included=len(parsed_assets),
        assets_excluded=len(excluded_assets),
    )

    # Build included assets list
    included_ids = [asset.external_id for asset in parsed_assets]

    return CovenantReport(
        id=str(uuid.uuid7()),
        facility_id=facility.id,
        computed_at=datetime.now(timezone.utc),
        effective_rate=effective_rate,
        status=status,
        threshold=facility.threshold,
        breach_consequence=facility.breach_consequence,
        summary=summary,
        included_assets=included_ids,
        excluded_assets=excluded_assets,
        raw_portfolio=raw_assets,
    )