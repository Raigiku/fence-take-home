"""Business logic for computing a covenant report.

This module orchestrates the full pipeline: validate facility, parse assets,
check eligibility, run the calculation, persist the result, and produce a
CovenantReport. It has zero HTTP/FastAPI dependencies.
"""

import uuid
from typing import Any

from lib.covenants.builder import build_report
from lib.covenants.models import CovenantReport
from lib.covenants.store import CovenantStore
from lib.errors import FacilityNotFoundError, ValidationError
from lib.facilities.pipeline import parse_and_filter_assets
from lib.facilities.provider import FacilityProvider


class ComputeCovenantService:
    """Orchestrates the compute-and-publish covenant pipeline."""

    def __init__(
        self,
        facility_provider: FacilityProvider,
        store: CovenantStore,
    ) -> None:
        self._facility_provider = facility_provider
        self._store = store

    def compute(
        self,
        facility_id: str,
        raw_assets: list[dict[str, Any]],
    ) -> CovenantReport:
        """Compute a covenant report for the given facility and portfolio.

        Args:
            facility_id: The facility identifier.
            raw_assets: The raw portfolio data from the originator.

        Returns:
            A complete CovenantReport.

        Raises:
            FacilityNotFoundError: If the facility_id is not found.
            ValidationError: If the portfolio is empty.
        """
        # Validate facility exists
        facility = self._facility_provider.get_facility(facility_id)
        if facility is None:
            msg = f"Facility not found: {facility_id}"
            raise FacilityNotFoundError(msg)

        # Validate non-empty portfolio
        if not raw_assets:
            msg = "Portfolio must contain at least one asset"
            raise ValidationError(msg)

        # Parse and filter assets
        included, excluded = parse_and_filter_assets(
            raw_assets=raw_assets,
            facility=facility,
        )

        # Build the covenant report
        report = build_report(
            facility=facility,
            raw_assets=raw_assets,
            parsed_assets=included,
            excluded_assets=excluded,
        )

        # Persist the report
        self._store.save(report)

        return report