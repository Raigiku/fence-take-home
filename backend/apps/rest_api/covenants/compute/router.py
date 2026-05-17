"""HTTP route for POST /v1/covenants.

This module contains only FastAPI-specific logic: request/response models,
route definition, and dependency injection. All business logic is in service.py.
"""

from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from fastapi import APIRouter
from lib.covenants.models import CovenantStatus
from pydantic import BaseModel, Field

from lib.covenants.models import CovenantReport

from apps.rest_api.dependencies import facility_provider, store
from .service import ComputeCovenantService

router = APIRouter()


class ComputeCovenantRequest(BaseModel):
    """Request body for computing a covenant report."""

    facility_id: str = Field(
        alias="facilityId",
        description="Identifier of the facility to compute the covenant for.",
    )
    assets: list[dict[str, Any]] = Field(
        min_length=1,
        description="Raw portfolio snapshot exported by the originator.",
    )

    model_config = {"populate_by_name": True}


_service = ComputeCovenantService(
    facility_provider=facility_provider,
    store=store,
)


def _rate_to_pct_str(value: Decimal) -> str:
    """Convert a decimal rate (0–1) to a percentage string (e.g. 0.1929 → "19.29%")."""
    return str((value * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) + "%"


def _report_to_dict(report: CovenantReport) -> dict[str, Any]:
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
    }
    return result


@router.post("/v1/covenants", status_code=201)
def compute_covenant(
    request_body: ComputeCovenantRequest,
) -> dict[str, Any]:
    report = _service.compute(
        facility_id=request_body.facility_id,
        raw_assets=request_body.assets,
    )
    return _report_to_dict(report)