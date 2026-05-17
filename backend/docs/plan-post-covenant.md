# Implementation Plan: POST /v1/facilities/{facilityId}/covenants

## Goal
Implement the compute-and-publish covenant endpoint that ingests a raw portfolio snapshot, normalises assets per-facility rules, computes the effective rate, determines compliance, persists the result, and returns a full covenant report.

---

## Part 1: For Human Review

### Core Behaviour
- Accept a `facilityId` and a JSON array of raw asset objects.
- Reject unknown `facilityId` with 404 via `FacilityProvider` interface.
- For each asset, parse using a facility-specific `AssetParser` that:
  - Extracts **normalized fields** (common across all facilities: `external_id`, `status`, `is_eligible`, `outstanding_amount`, etc.)
  - Extracts **proprietary fields** (facility-specific: `interest_rate_percentage` for A, `total_fee_amount`/`tenor_days` for B, `fee_percentage`/`repayment_months` for C)
  - Returns a `ParsedAsset` model containing both normalized and proprietary data
- Run eligibility rules on **normalized fields only**; collect included assets and excluded assets with reasons.
- Apply the facility-specific calculation formula to included assets, reading from **proprietary data** as needed.
- Compare the computed rate against the facility threshold; set `COMPLIANT` or `BREACH`.
- Persist parsed assets and the report via abstract `DataStorage` and `CovenantPublisher` interfaces (concrete storage is out of scope for this plan).
- Return the full `CovenantReport` JSON.

### Edge Cases
- Empty portfolio array → 400 validation error.
- Facility A: `status` values `"Open"` and `"OPEN"` must be treated as `"open"` (case-insensitive).
- Facility A: `interest_rate_percentage: null` → asset excluded.
- Facility B: `status` values `"PERFORMING"` and `"Performing"` must be treated as `"performing"` (case-insensitive).
- Facility B: `outstanding_principal_amount == 0` → asset excluded.
- Facility C: `status` values `"ACTIVE"` must be treated as `"active"` (case-insensitive).
- Facility C: `outstanding_amount == 0` → asset excluded.
- Missing required field in an asset → asset excluded with reason `"<field> is missing"`.
- Division by zero (no eligible assets) → `effectiveRate: 0.0`, status depends on threshold comparison.

### Error Handling
- Unknown `facilityId` → 404 `ErrorCodeFacilityNotFound`.
- Empty portfolio → 400 `VALIDATION_ERROR`.
- Unexpected server error → 500 generic `ApplicationError`.

### Risks
- **No tests yet** — we'll be changing logic blind. Add at least one happy-path test per facility.
- **Floating-point precision** — financial calculations should use `Decimal` or round carefully to 2 decimal places.
- **Date parsing** — Facility B uses ISO 8601, Facility C uses `dd/mm/yyyy`. Tenor calculations must handle both.

### Decisions
- **Audit trail**: All fields involved in a calculation must be stored for auditability. This includes the raw portfolio data, the parsed normalized + proprietary fields, and the resulting covenant report. The `DataStorage` interface must support persisting the full input that fed each computation.
- **ID format**: Use UUIDv7 for all covenant report IDs. UUIDv7 is time-sortable, which is useful for chronological queries on covenant reports without needing a separate timestamp index.

### What This Does NOT Do
- Does not implement any concrete storage (DB or Smart Contract). Only defines interfaces.
- Does not implement authentication or authorisation.
- Does not implement async/background processing. Computation is synchronous.
- Does not implement pagination for the list endpoint (that's a separate task).

---

## Part 2: Technical Plan (for AI agents)

### Reference Implementations
None in this codebase — this is the first feature.

### Data Flow

```
Raw JSON (originator-specific)
        │
        ▼
┌─────────────────────┐
│  FacilityProvider   │ ← fetch facility config by ID, validate existence
│    (interface)      │
└─────────────────────┘
        │
        ▼
┌─────────────────────┐
│  AssetParser        │ ← depends on facility config (field_map)
│    (interface)      │    extracts normalized + proprietary fields
└─────────────────────┘
        │
        ▼
  ParsedAsset model
  ┌──────────────────────────────────────────┐
  │  normalized fields (common across all):  │
  │    external_id, status, is_eligible,     │
  │    outstanding_amount, amount, etc.       │
  │                                          │
  │  proprietary_data (facility-specific):   │
  │    { interest_rate_percentage: 20.86 }   │  ← Facility A
  │    { total_fee_amount, total_principal_.. │  ← Facility B
  │    { fee_percentage, origination_date, .. │  ← Facility C
  └──────────────────────────────────────────┘
        │
        ├──► EligibilityEngine (works on normalized fields only)
        │
        ├──► CalculationStrategy (receives ParsedAsset, reads proprietary_data)
        │
        ▼
┌─────────────────────┐
│  DataStorage        │ ← save ParsedAsset models (interface)
│    (interface)      │    audit trail of what was ingested
└─────────────────────┘
        │
        ▼
┌─────────────────────┐
│  CovenantPublisher  │ ← publish the report (interface)
│    (interface)      │
└─────────────────────┘
        │
        ▼
  CovenantReport → HTTP 201 response
```

### File Structure
```
backend/apps/rest_api/
  main.py                 # FastAPI app, route definitions
  requirements.txt        # Dependencies
backend/lib/
  facilities/
    __init__.py           # Facility registry loader
    registry.py           # FACILITIES dict with configs for A, B, C
    provider.py           # FacilityProvider protocol + InMemoryFacilityProvider
    models.py             # Pydantic models: FacilityConfig
  parsing/
    __init__.py           # Parser registry
    parser.py             # AssetParser protocol + FacilityAssetParser impl
    models.py             # ParsedAsset model (normalized + proprietary_data)
  calculations/
    __init__.py           # Calculation strategy registry
    strategies.py         # weighted_average_irr, portfolio_fee_yield, weighted_annualized_fee
  eligibility/
    __init__.py           # Eligibility engine
    engine.py             # check_eligibility(asset, rules) -> (bool, list[str])
  covenants/
    __init__.py           # Covenant report builder
    builder.py            # build_report(facility, assets) -> CovenantReport
    publisher.py          # CovenantPublisher protocol ONLY
    models.py             # CovenantReport, ExcludedAsset, CovenantSummary
  storage/
    __init__.py           # Storage module
    interface.py          # DataStorage protocol ONLY
```

### Changes

#### 1. Facility Registry (`backend/lib/facilities/`)
- **File**: `backend/lib/facilities/registry.py`
- **What**: Define `FACILITIES` dict with three entries (`facility-a`, `facility-b`, `facility-c`). Each entry contains:
  - `id`, `name`, `field_map` (dict: canonical_field → originator_field)
  - `eligibility_rules` (list of dicts: field, expected, case_sensitive, required)
  - `calculation_strategy` (string key referencing a function)
  - `threshold` (float)
- **Pattern**: Simple dict registry. Could be loaded from JSON/YAML in production.
- **Notes**: Field maps are inverted — `canonical → originator` so the normaliser knows which originator field to read for each canonical field.

#### 1b. Facility Provider Interface (`backend/lib/facilities/`)
- **File**: `backend/lib/facilities/provider.py`
- **What**: Define an abstract `FacilityProvider` protocol / interface:
  - `get_facility(facility_id: str) -> FacilityConfig | None`
  - `list_facilities() -> list[FacilityConfig]`
- **Pattern**: Protocol class or ABC. No IO operations.
- **Notes**: The `InMemoryFacilityProvider` implementation wraps the `FACILITIES` dict. Future implementations could fetch from a database or external service.

#### 2. Asset Parser (`backend/lib/parsing/`)
- **File**: `backend/lib/parsing/parser.py`
- **What**: Define `AssetParser` protocol / interface:
  - `parse(raw_asset: dict, facility: FacilityConfig) -> ParsedAsset`
  - `InMemoryAssetParser` implementation that uses the facility's `field_map` to extract normalized fields and collects remaining facility-specific fields into `proprietary_data`.
- **File**: `backend/lib/parsing/models.py`
- **What**: `ParsedAsset` Pydantic model with two sections:
  - **normalized fields** (common across all facilities): `external_id`, `status`, `is_eligible`, `outstanding_amount`, `amount`
  - **proprietary_data**: `dict[str, Any]` — facility-specific fields kept as-is (e.g., `interest_rate_percentage` for A, `total_fee_amount`/`created_at`/`due_date` for B, `fee_percentage`/`origination_date`/`maturity_date` for C)
- **Pattern**: The parser knows which fields are normalized (defined in `field_map`) and which are proprietary (everything else the facility cares about). Eligibility works on normalized fields; calculations read from `proprietary_data`.
- **Notes**: Case normalisation for string fields (e.g., `"OPEN"` → `"open"`) happens during parsing.

#### 3. Eligibility Engine (`backend/lib/eligibility/`)
- **File**: `backend/lib/eligibility/engine.py`
- **What**: `check_eligibility(parsed_asset: ParsedAsset, rules: list[dict]) -> (bool, list[str])`
- **Pattern**: Iterate rules. For each rule:
  - If `required: true` and field is missing/null → fail.
  - If `expected` is provided, compare value (case-insensitive if specified).
  - Collect all failure reasons.
- **Notes**: Operates on **normalized fields only**. Returns `(True, [])` if all pass, else `(False, [reason1, reason2, ...])`.

#### 4. Calculation Strategies (`backend/lib/calculations/`)
- **File**: `backend/lib/calculations/strategies.py`
- **What**: Three functions, each receiving `list[ParsedAsset]` and reading from `proprietary_data`:
  - `weighted_average_irr(assets: list[ParsedAsset]) -> float`
    - Reads `interest_rate_percentage` from `proprietary_data`
    - `Σ(outstanding_amount × interest_rate_percentage) / Σ(outstanding_amount)`
  - `portfolio_fee_yield(assets: list[ParsedAsset]) -> float`
    - Reads `total_fee_amount`, `total_principal_amount`, `created_at`, `due_date` from `proprietary_data`
    - For each asset: `fee_yield = (total_fee_amount / total_principal_amount) × (365 / tenor_days)`
    - `tenor_days = (due_date - created_at).days`
    - `Σ(outstanding_principal_amount × fee_yield) / Σ(outstanding_principal_amount)`
  - `weighted_annualized_fee(assets: list[ParsedAsset]) -> float`
    - Reads `fee_percentage`, `origination_date`, `maturity_date` from `proprietary_data`
    - For each asset: `annualized_fee = fee_percentage × (12 / repayment_months)`
    - `repayment_months = months_between(origination_date, maturity_date)`
    - `Σ(outstanding_amount × annualized_fee) / Σ(outstanding_amount)`
- **Pattern**: Pure functions. Accept list of parsed assets, return float. Each strategy knows which `proprietary_data` keys it needs.
- **Notes**: Use `datetime` for date math. Round to 2 decimal places at the end.

#### 5. Covenant Report Builder (`backend/lib/covenants/`)
- **File**: `backend/lib/covenants/builder.py`
- **What**: `build_report(facility: FacilityConfig, parsed_assets: list[ParsedAsset], excluded: list[ExcludedAsset]) -> CovenantReport`
- **Steps**:
  1. Receive already-parsed assets and excluded list (parsing and eligibility done upstream).
  2. If `included` is empty → `effective_rate = 0.0`.
  3. Else → call calculation strategy, round to 2 decimal places.
  4. Compare against threshold → `COMPLIANT` or `BREACH`.
  5. Build and return `CovenantReport`.
- **File**: `backend/lib/covenants/models.py`
- **What**: `CovenantReport`, `CovenantSummary`, `ExcludedAsset` Pydantic models matching the OpenAPI spec.

#### 6. Publisher Interface (`backend/lib/covenants/publisher.py`)
- **File**: `backend/lib/covenants/publisher.py`
- **What**: Define an abstract protocol / interface ONLY:
  - `CovenantPublisher` with `publish(report: CovenantReport) -> str` (returns UUIDv7 id).
- **Pattern**: Protocol class or ABC. No implementation.
- **Notes**: Concrete implementations (DB, Smart Contract, in-memory) are out of scope for this plan. The route will depend on this interface. IDs are UUIDv7 (time-sortable).

#### 7. Data Storage Interface (`backend/lib/storage/`)
- **File**: `backend/lib/storage/interface.py`
- **What**: Define an abstract protocol / interface ONLY:
  - `DataStorage` with:
    - `save_parsed_assets(facility_id: str, assets: list[ParsedAsset]) -> None`
    - `save_raw_portfolio(facility_id: str, raw_assets: list[dict]) -> None`
- **Pattern**: Protocol class or ABC. No implementation.
- **Notes**: Concrete implementations (DB, in-memory) are out of scope for this plan. Both the raw portfolio and the parsed assets must be stored for auditability — any field that was involved in a calculation must be retrievable for independent verification.

#### 8. FastAPI Route (`backend/apps/rest_api/main.py`)
- **File**: `backend/apps/rest_api/main.py`
- **What**: Update `compute_covenant` to:
  - Accept `facilityId: str` and `request_body: list[dict]`.
  - Fetch facility config via `FacilityProvider.get_facility(facilityId)` → 404 if not found.
  - Parse each raw asset via `AssetParser.parse(raw, facility)`.
  - Run eligibility engine on each `ParsedAsset`.
  - Call `DataStorage.save_parsed_assets(facilityId, parsed_assets)`.
  - Call `build_report(facility, included, excluded)`.
  - Call `CovenantPublisher.publish(report)`.
  - Return report with 201 status.
- **Pattern**: Keep route thin — orchestrate the pipeline, delegate to interfaces.

### Dependencies & Order
1. Define facility config models and registry (`FacilityConfig`, `FACILITIES` dict).
2. Define `FacilityProvider` interface + `InMemoryFacilityProvider`.
3. Define `ParsedAsset` model and `AssetParser` interface + `InMemoryAssetParser`.
4. Implement eligibility engine (operates on normalized fields).
5. Implement calculation strategies (read from `proprietary_data`).
6. Define `CovenantReport` models and `CovenantPublisher` interface.
7. Define `DataStorage` interface.
8. Implement report builder.
9. Wire into FastAPI route.
10. Add sample data files for testing.

### Testability Assessment
- **Unit tests**: Feasible. Test each calculation strategy with known inputs/outputs. Test eligibility engine with edge cases. Test parser with sample JSON per facility. Test builder end-to-end.
- **Integration tests**: Feasible. Spin up FastAPI `TestClient`, POST sample payloads, assert response shapes. Use mock implementations for `DataStorage` and `CovenantPublisher`.
- **Test directory**: `backend/tests/` with `test_calculations.py`, `test_eligibility.py`, `test_parser.py`, `test_api.py`.

### Rollback
- New endpoint, rollback is just reverting the route code. No persistent storage changes in this plan.
