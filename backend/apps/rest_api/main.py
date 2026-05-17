"""Fence Calculation Agency — FastAPI application entry point.

This module wires up the FastAPI app: mounts routers, registers error handlers,
and provides the health check endpoint. All business logic lives in service
modules under the route folders.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from lib.errors import FacilityNotFoundError, ValidationError

# Route routers
from covenants.compute.router import router as compute_covenant_router
from covenants.list.router import router as list_covenants_router

app = FastAPI(title="Fence Calculation Agency", version="1.0.0")

# --- Error handlers ---


@app.exception_handler(FacilityNotFoundError)
async def facility_not_found_handler(
    request: Request, exc: FacilityNotFoundError
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={
            "userVisible": exc.user_visible,
            "message": str(exc),
            "errorCode": exc.error_code,
            "data": None,
        },
    )


@app.exception_handler(ValidationError)
async def validation_error_handler(
    request: Request, exc: ValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "code": exc.error_code,
            "errors": str(exc),
        },
    )


# --- Routes ---

app.include_router(compute_covenant_router)
app.include_router(list_covenants_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
