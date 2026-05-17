"""Business logic for listing covenant reports.

This module has zero HTTP/FastAPI dependencies. It validates the facility
and queries persisted reports via the CovenantStore interface.
"""

from __future__ import annotations

import logging
from dataclasses import asdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from lib.covenants.anchor import CovenantAnchor
from lib.covenants.models import CovenantStatus, OnChainCovenant
from lib.covenants.store import CovenantStore
from lib.errors import FacilityNotFoundError
from lib.facilities.provider import FacilityProvider

logger = logging.getLogger(__name__)


class ListCovenantsService:
    """Lists covenant reports, enriched with on-chain data."""

    def __init__(
        self,
        facility_provider: FacilityProvider,
        store: CovenantStore,
        anchor: CovenantAnchor,
    ) -> None:
        self._facility_provider = facility_provider
        self._store = store
        self._anchor = anchor

    def list_covenants(
        self,
        facility_id: str | None = None,
        sort: str = "-computedAt",
        limit: int = 20,
        page: int = 1,
    ) -> dict[str, Any]:
        """List covenant reports, optionally filtered by facility.

        Args:
            facility_id: If provided, filter to this facility's reports.
                If None, return reports for all facilities.
            sort: Sort order (e.g. '-computedAt' for descending).
            limit: Page size.
            page: Page number.

        Returns:
            A paginated response dict.

        Raises:
            FacilityNotFoundError: If facility_id is provided but not found.
        """
        if facility_id is not None:
            facility = self._facility_provider.get_facility(facility_id)
            if facility is None:
                msg = f"Facility not found: {facility_id}"
                raise FacilityNotFoundError(msg)

        reports = self._store.list_reports(facility_id=facility_id)

        # Sort by computed_at (descending by default)
        reverse = sort.startswith("-")
        sort_key = sort.lstrip("-")
        reports.sort(
            key=lambda r: getattr(r, sort_key, r.computed_at),
            reverse=reverse,
        )

        # Paginate
        total_items = len(reports)
        total_pages = max(1, (total_items + limit - 1) // limit)
        start = (page - 1) * limit
        end = start + limit
        page_reports = reports[start:end]

        # Fetch on-chain covenant data for each unique facility in the page
        facility_ids = {r.facility_id for r in page_reports}
        on_chain_covenants: dict[str, OnChainCovenant | None] = {}
        for fid in facility_ids:
            try:
                on_chain_covenants[fid] = self._anchor.get_covenant(fid)
            except Exception:
                logger.warning("Failed to read on-chain covenant for facility %s", fid, exc_info=True)
                on_chain_covenants[fid] = None

        return {
            "totalItems": total_items,
            "itemsPerPage": limit,
            "totalPages": total_pages,
            "currentPage": page,
            "data": [
                _report_to_dict(r, on_chain_covenants.get(r.facility_id))
                for r in page_reports
            ],
        }


def _rate_to_pct_str(value: Decimal) -> str:
    """Convert a decimal rate (0–1) to a percentage string (e.g. 0.1929 → "19.29%")."""
    return str((value * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) + "%"


def _on_chain_covenant_to_dict(covenant: OnChainCovenant) -> dict[str, Any]:
    """Convert an OnChainCovenant to a JSON-serializable dict."""
    return {
        "rate": _rate_to_pct_str(covenant.rate),
        "reportHash": covenant.report_hash,
        "timestamp": covenant.timestamp,
    }


def _report_to_dict(
    report: Any, on_chain_covenant: OnChainCovenant | None = None
) -> dict[str, Any]:
    """Convert a CovenantReport dataclass to a JSON-serializable dict."""
    result: dict[str, Any] = {
        "id": report.id,
        "facilityId": report.facility_id,
        "computedAt": report.computed_at.isoformat(),
        "effectiveRate": _rate_to_pct_str(report.effective_rate),
        "status": report.status.value,
        "threshold": _rate_to_pct_str(report.threshold),
        **({"breachConsequence": report.breach_consequence} if report.status == CovenantStatus.BREACH else {}),
        "summary": asdict(report.summary),
        "includedAssets": report.included_assets,
        "excludedAssets": [asdict(e) for e in report.excluded_assets],
        "anchorReceipt": (
            {
                "txHash": report.anchor_receipt.tx_hash,
                "blockNumber": report.anchor_receipt.block_number,
                "onChainHash": report.anchor_receipt.on_chain_hash,
                "onChainRate": _rate_to_pct_str(report.anchor_receipt.on_chain_rate),
            }
            if report.anchor_receipt
            else None
        ),
        "onChainCovenant": (
            _on_chain_covenant_to_dict(on_chain_covenant)
            if on_chain_covenant is not None and report.anchor_receipt is not None
            else None
        ),
    }
    return result