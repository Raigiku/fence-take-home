from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from apps.rest_api.dependencies import anchor, facility_provider, store
from .service import ListCovenantsService

router = APIRouter()

_service = ListCovenantsService(
    facility_provider=facility_provider,
    store=store,
    anchor=anchor,
)


@router.get("/v1/covenants")
def list_covenants(
    facilityId: str | None = None,
    sort: str = "-computedAt",
    limit: int = 20,
    page: int = 1,
) -> dict[str, Any]:
    return _service.list_covenants(
        facility_id=facilityId,
        sort=sort,
        limit=limit,
        page=page,
    )