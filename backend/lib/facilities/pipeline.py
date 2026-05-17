"""Facility pipeline: parse raw assets and filter by eligibility."""

from lib.facilities.facility import Facility
from lib.facilities.models import ExcludedAsset, ParsedAsset


def parse_and_filter_assets(
    raw_assets: list[dict],
    facility: Facility,
) -> tuple[list[ParsedAsset], list[ExcludedAsset]]:
    """Parse raw assets and filter by eligibility.

    Args:
        raw_assets: The raw asset dicts from the originator.
        facility: The facility implementation.

    Returns:
        A tuple of (included_assets, excluded_assets).
    """
    included: list[ParsedAsset] = []
    excluded: list[ExcludedAsset] = []

    for raw_asset in raw_assets:
        parsed = facility.parse_asset(raw_asset)
        is_eligible, reasons = facility.check_eligibility(parsed)

        if is_eligible:
            included.append(parsed)
        else:
            excluded.append(
                ExcludedAsset(
                    external_id=parsed.external_id,
                    reasons=reasons,
                )
            )

    return included, excluded