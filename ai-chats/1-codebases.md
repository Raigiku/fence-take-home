User: read the problem statement, tell me what boundaries at the execution level exist, for example, how many codebases should we write

GitHub Copilot: Based on the problem statement, here are the execution-level boundaries:

## Number of Codebases
**Two codebases maximum**, but functionally one system:

1. **FastAPI application** — the core system that ingests portfolio data, normalizes it, runs eligibility checks, computes effective rates per facility's rules, and produces covenant reports.
2. **Smart Contract (or database fallback)** — stores and publishes the computed rates as a source of truth for independent verification. The prompt explicitly says a database is acceptable if the Smart Contract becomes too time-consuming.

The three facilities are **not** separate codebases. They are configurations or plugin-like rulesets within the single FastAPI app.

## Time Boundary
**2–4 hours total.** The instructions explicitly say to prioritize "clarity of thought and decision-making over completeness or perfection." This means you should not build a full production deployment pipeline, extensive test suites, or a frontend.

## Scope Boundaries
What is **in scope**:
- Ingesting the three sample JSON files
- Handling variable asset data models and calculation logic across facilities
- Computing effective rates and covenant status
- Producing the specified covenant report format
- Publishing/storing the result (Smart Contract or DB)
- A README with reasoning, trade-offs, and setup instructions

What is **out of scope** (unless you want to go beyond):
- Real-time streaming ingestion
- Authentication/authorization
- Frontend UI
- Deployment infrastructure (Docker, K8s, CI/CD)
- Comprehensive test coverage (unit tests for the critical path are enough)
- Actual blockchain deployment (local/hardhat is fine)

## Key Flexibility
The Smart Contract requirement is **soft**. If you spend more than ~30–45 minutes on it, the prompt suggests falling back to a database table that acts as an immutable audit log. The evaluators care more about the *architecture and reasoning* than whether you deployed to a testnet.

## Recommendation
Build **one FastAPI app** with a pluggable facility configuration layer (e.g., a registry of facility schemas + calculation strategies), and **one lightweight storage layer** (SQLite/PostgreSQL is fine, or a simple Solidity contract if you're comfortable). Don't create three separate services or repos.

User: ok lets start by creating the fastapi codebase, just start with a basic scratch hello world template, nothing complicated

GitHub Copilot: I'll create a minimal FastAPI hello-world scaffold in the `fence` workspace. 

Created [](file:///Users/die/Documents/code-projects/fence/main.py)

Created [](file:///Users/die/Documents/code-projects/fence/requirements.txt)

Created [](file:///Users/die/Documents/code-projects/fence/README.md)

Done. I created three files in fence:

- **main.py** — FastAPI app with two endpoints: `GET /` (hello world) and `GET /health` (health check)
- **requirements.txt** — `fastapi` and `uvicorn`
- **README.md** — setup and run instructions

To run it locally:

```bash
cd /Users/die/Documents/code-projects/fence
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open http://127.0.0.1:8000/docs for the interactive API docs.

Let me know when you're ready to add the facility ingestion and calculation logic.

Made changes.

User: ok, now think about how the rest api should be structued based on the #file:problem_statement.md 

GitHub Copilot: Based on the problem statement, here is the REST API design:

## Resources

| Resource | Description |
|----------|-------------|
| `Facility` | A credit facility with its own asset model, calculation rules, and covenant threshold. |
| `Asset` | A portfolio asset reported by an originator. Scoped to a facility. |
| `Covenant` | A computed covenant report (effective rate, compliance status, asset breakdown). |

## URL Structure

| Operation | Method | URL |
|-----------|--------|-----|
| List facilities | `GET` | `/v1/facilities` |
| Get facility | `GET` | `/v1/facilities/:id` |
| List facility assets | `GET` | `/v1/facilities/:id/assets` |
| Ingest assets (replace portfolio) | `POST` | `/v1/facilities/:id/assets` |
| Get asset | `GET` | `/v1/assets/:id` |
| List covenant reports | `GET` | `/v1/facilities/:id/covenants` |
| Compute & publish covenant | `POST` | `/v1/facilities/:id/covenants` |
| Get covenant report | `GET` | `/v1/covenants/:id` |

## Key Endpoints

### `POST /v1/facilities/:id/assets` — Ingest Portfolio Data
Replaces the facility's current asset portfolio with the uploaded snapshot.

**Request:**
```json
[
  {
    "external_id": "EDU-STU-10001",
    "effective_date": "2024-06-25",
    ...
  }
]
```

**Response:** `201 Created`
```json
{
  "facilityId": "facility-a",
  "ingestedAt": "2026-01-15T10:30:00Z",
  "totalAssets": 8,
  "errors": []
}
```

### `POST /v1/facilities/:id/covenants` — Compute & Publish
Triggers calculation on the facility's current assets, persists the result, and publishes it (to Smart Contract or DB).

**Request:** Empty body (or optional `{"asOfDate": "2026-01-15"}`).

**Response:** `201 Created`
```json
{
  "id": "cov-abc123",
  "facilityId": "facility-a",
  "computedAt": "2026-01-15T10:30:00Z",
  "effectiveRate": 19.85,
  "status": "COMPLIANT",
  "threshold": 22.0,
  "summary": {
    "totalAssetsEvaluated": 8,
    "assetsIncluded": 4,
    "assetsExcluded": 4
  },
  "includedAssets": ["EDU-STU-10001", "EDU-STU-10002", "EDU-STU-10004", "EDU-STU-10005"],
  "excludedAssets": [
    {
      "externalId": "EDU-STU-10003",
      "reasons": ["is_eligible is false", "loan_status is delinquent"]
    },
    {
      "externalId": "EDU-STU-10006",
      "reasons": ["status is closed", "is_eligible is false"]
    },
    {
      "externalId": "EDU-STU-10007",
      "reasons": ["status is OPEN (case mismatch — expected 'open')"]
    },
    {
      "externalId": "EDU-STU-10008",
      "reasons": ["interest_rate_percentage is null"]
    }
  ]
}
```

### `GET /v1/facilities/:id/covenants` — List Reports
Supports `?sort=-computedAt&limit=1` to get the latest.

**Response:** `200 OK` (paginated envelope)
```json
{
  "totalItems": 12,
  "itemsPerPage": 20,
  "totalPages": 1,
  "currentPage": 1,
  "data": [{...}]
}
```

## Query Surface (List Endpoints)

| Param | Purpose |
|-------|---------|
| `sort` | e.g., `sort=-computedAt` |
| `fields` | Field selection, e.g., `fields=id,effectiveRate,status` |
| `include` | Expansion, e.g., `include=facility` |
| `limit` / `page` | Offset pagination |

## Design Rationale

- **Why `POST /assets` replaces instead of appending:** Portfolio data is a snapshot. Originators re-export the full book; partial updates are not supported in the problem statement.
- **Why `POST /covenants` creates a report:** Computing the rate is idempotent given the same asset set, but each computation is a distinct audit event. The POST creates an immutable covenant record.
- **No action endpoints:** `/compute` or `/publish` are not needed — the HTTP method carries the intent. `POST /covenants` both computes and publishes.
- **Case-insensitive status matching:** Facility A has `"Open"` and `"OPEN"` — normalization happens during ingestion or calculation, not via a separate endpoint.
- **Smart Contract vs DB:** The API is agnostic. `POST /covenants` returns a `publishedAt` and `txHash` (or `dbRecordId`) depending on the storage backend.

## Error Shapes

**Validation (400):**
```json
{
  "code": "VALIDATION_ERROR",
  "errors": {
    "assets[0].external_id": "required field missing"
  }
}
```

**Application (4xx/5xx):**
```json
{
  "userVisible": false,
  "message": "Facility not found",
  "errorCode": "ErrorCodeFacilityNotFound",
  "data": null
}
```

## Next Steps

This design gives you:
1. A clean ingestion endpoint for the three JSON samples
2. A compute-and-publish endpoint that produces the exact covenant report format required
3. Immutable, auditable covenant records
4. Room to grow (field selection, pagination, expansion)

Ready to implement this structure?

User: what are the minimum amount of endpoints we need to ocmply with the problem?

GitHub Copilot: The strict minimum is **2 endpoints**:

1. **`POST /v1/facilities/{facilityId}/covenants`**
   - Accepts the raw portfolio JSON in the request body
   - Normalizes/validates the assets against that facility's rules
   - Computes the effective rate
   - Publishes the result (to Smart Contract or DB)
   - Returns the full covenant report (rate, status, included/excluded assets)

2. **`GET /v1/covenants/{covenantId}`**
   - Retrieves a published covenant report by ID
   - Lets both parties independently verify the computed value

That's it. You don't need a separate ingestion endpoint — the portfolio data can be passed inline at compute time. You don't need a facility list endpoint if the client already knows the facility IDs (`facility-a`, `facility-b`, `facility-c`).

---

**Practical minimum (3 endpoints):**

Add **`GET /v1/facilities/{facilityId}/covenants`** to list or get the latest report for a facility without remembering the covenant ID. This is convenient but not strictly required for compliance.

---

**Why not fewer?**

- You need at least one write endpoint to compute and publish.
- You need at least one read endpoint so both parties can verify independently.
- A single `POST` that both computes and returns the result isn't enough — the result must be *stored/published* as a source of truth, and the read endpoint proves it was persisted and is retrievable.

User: ok, we are gonna implement 3 the routes, create the openapi spec file for them i nthe docs folder

GitHub Copilot: Created [](file:///Users/die/Documents/code-projects/fence/backend/docs/openapi.yaml)

Done. I created openapi.yaml with the three routes:

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/v1/facilities/{facilityId}/covenants` | Compute & publish a covenant report from a raw portfolio snapshot |
| `GET` | `/v1/facilities/{facilityId}/covenants` | List paginated reports for a facility |
| `GET` | `/v1/covenants/{covenantId}` | Retrieve a single report for independent verification |

It also includes all the schemas (`CovenantReport`, `CovenantSummary`, `ExcludedAsset`, `PaginatedCovenantReports`) and the two error shapes (`ValidationError`, `ApplicationError`) aligned with the project conventions.

Ready to implement the FastAPI handlers next?

Made changes.

User: ok so in the route for "Compute and publish a covenant report" we ingest the data, calc the effective interest rate and publish it with a smart contract?

GitHub Copilot: Yes, exactly. The `POST /v1/facilities/{facilityId}/covenants` endpoint is a **single-shot pipeline**:

1. **Ingest** — Accepts the raw portfolio JSON in the request body
2. **Normalize & Validate** — Maps originator-specific fields to the facility's canonical model, runs eligibility checks
3. **Compute** — Applies the facility-specific formula to calculate the effective rate
4. **Publish** — Stores the result immutably (Smart Contract or database) so both parties can verify it
5. **Return** — Responds with the full `CovenantReport`

This keeps the API surface minimal. The client doesn't need to call `/ingest` then `/compute` then `/publish` — one POST does it all, and the returned report includes everything needed for verification.

The "publish" step is abstracted. For the challenge, you can implement it as:
- **Smart Contract** (ideal) — write the rate, timestamp, and hash to an on-chain contract, return the `txHash`
- **Database fallback** (acceptable per the instructions) — append-only table with the report, return the `id`

Both satisfy the requirement that "both parties must be able to independently verify its value."

Ready to start implementing the handlers?

User: the data ingested has different kinds of structures depending on the origin of the data. How is our design planned for this?

GitHub Copilot: The design handles this through **three layers** in the backend:

## 1. OpenAPI — Loose Ingestion Schema
The `POST /facilities/{facilityId}/covenants` request body is intentionally permissive:

```yaml
schema:
  type: array
  items:
    type: object
    additionalProperties: true
```

This accepts any originator shape because the `facilityId` path parameter tells the backend **which parser to apply**. The API doesn't try to validate the raw payload upfront — validation is facility-scoped.

## 2. Backend — Facility Registry + Strategy Pattern
The backend maintains a **facility registry** (a dict or config file) where each facility defines:

- **Field mappings** — How to extract canonical fields from the originator's schema
- **Eligibility rules** — Which fields to check and what values are required
- **Calculation formula** — The facility-specific math

Example registry entry for Facility A:

```python
FACILITY_A = {
    "id": "facility-a",
    "name": "Educa Capital I",
    "field_map": {
        "external_id": "external_id",
        "status": "status",
        "is_eligible": "is_eligible",
        "loan_status": "loan_status",
        "outstanding_amount": "outstanding_amount",
        "interest_rate_percentage": "interest_rate_percentage",
    },
    "eligibility": [
        {"field": "status", "expected": "open", "case_sensitive": False},
        {"field": "is_eligible", "expected": True},
        {"field": "loan_status", "expected": "current", "case_sensitive": False},
        {"field": "interest_rate_percentage", "required": True},
    ],
    "calculation": "weighted_average_irr",  # references a strategy function
    "threshold": 22.0,
}
```

## 3. Per-Facility Normalization
When a request hits `POST /facilities/{facilityId}/covenants`:

1. Look up the facility config by `facilityId`
2. For each raw asset, apply the facility's **field map** to extract canonical values
3. Run the facility's **eligibility rules** against the canonical asset
4. If eligible, feed the canonical values into the facility's **calculation strategy**
5. Return the report

This means:
- **Facility A** looks for `interest_rate_percentage`, `loan_status`, etc.
- **Facility B** looks for `total_principal_amount`, `total_fee_amount`, `created_at`, `due_date`
- **Facility C** looks for `fee_percentage`, `origination_date`, `maturity_date`

The API surface stays flat — one endpoint, one payload shape (`array<object>`) — but the backend behavior is fully polymorphic.

## Does the OpenAPI Need Updating?
The current spec already supports this with `additionalProperties: true`. If you want to be more explicit, we could add a `description` note that the payload shape is originator-defined and validated server-side. But the contract as written is correct.

Ready to implement the facility registry and calculation strategies?

User: can we use a string enum for the facility id?

GitHub Copilot: Yes, absolutely. Given we only have three known facilities in the challenge, an enum makes the contract explicit and gives Swagger UI a dropdown. If a new facility is onboarded, the enum gets updated alongside the backend registry.

I'll update the three `facilityId` parameter definitions in the spec. 




```

```





```

```
Done. Both `facilityId` path parameters now use an explicit enum:

```yaml
schema:
  type: string
  enum:
    - facility-a
    - facility-b
    - facility-c
```

This makes the contract self-documenting — Swagger UI will render a dropdown instead of a free-text field, and clients immediately know which facilities are supported. When a new facility is onboarded, the enum and the backend registry get updated together.

Ready to move on to implementing the FastAPI handlers and facility registry?

Made changes.

User: ok lets plan implementation. just for the scaffold routes, no logic just hello world in each route

GitHub Copilot: Read [](file:///Users/die/Documents/code-projects/fence/backend/apps/rest_api/main.py)




```

```


Read [](file:///Users/die/Documents/code-projects/fence/backend/apps/rest_api/main.py)

Done. The scaffold is in place with four routes:

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/health` | Health check |
| `POST` | `/v1/facilities/{facilityId}/covenants` | Compute & publish |
| `GET` | `/v1/facilities/{facilityId}/covenants` | List reports |
| `GET` | `/v1/covenants/{covenantId}` | Retrieve single report |

All are returning simple hello-world responses right now. Ready to wire in the facility registry and calculation logic next?

Made changes.

User: now create a plan for impl the post covenant route

GitHub Copilot: Read [](file:///Users/die/Documents/code-projects/fence)

Read [](file:///Users/die/Documents/code-projects/fence/backend/apps/rest_api/main.py)

Read [](file:///Users/die/Documents/code-projects/fence/backend)

Read [](file:///Users/die/Documents/code-projects/fence/backend/apps/rest_api)

Created [](file:///Users/die/Documents/code-projects/fence/backend/docs/plan-post-covenant.md)

## Implementation Plan: POST /v1/facilities/{facilityId}/covenants

### Goal
Implement the compute-and-publish covenant endpoint that ingests a raw portfolio snapshot, normalises assets per-facility rules, computes the effective rate, determines compliance, persists the result, and returns a full covenant report.

---

## Part 1: For Human Review

> Review this section and approve, adjust, or add items. Skip Part 2 — that's for the AI.

### Core Behaviour
- Accept a `facilityId` and a JSON array of raw asset objects.
- Reject unknown `facilityId` with 404.
- For each asset, extract canonical fields using the facility's field map.
- Run eligibility rules; collect included assets and excluded assets with reasons.
- Apply the facility-specific calculation formula to included assets.
- Compare the computed rate against the facility threshold; set `COMPLIANT` or `BREACH`.
- Persist the report immutably (DB table for now; Smart Contract abstraction layer).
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

### Open Questions
- Should we store the raw portfolio alongside the report for audit? (Recommended: yes, in a separate table or JSONB column.)
- Should the `id` be a UUID or a prefixed string like `cov-{facility}-{timestamp}-{seq}`? (Recommended: UUID for simplicity.)

### What This Does NOT Do
- Does not implement an actual Smart Contract. Uses a database table with an abstraction interface so a Smart Contract backend can be swapped in later.
- Does not implement authentication or authorisation.
- Does not implement async/background processing. Computation is synchronous.
- Does not implement pagination for the list endpoint (that's a separate task).

---

## Part 2: Technical Plan (for AI agents — human can skip)

### Reference Implementations
None in this codebase — this is the first feature.

### File Structure
```
backend/apps/rest_api/
  main.py                 # FastAPI app, route definitions
  requirements.txt        # Dependencies
backend/lib/
  facilities/
    __init__.py           # Facility registry loader
    registry.py           # FACILITIES dict with configs for A, B, C
    models.py             # Pydantic models: FacilityConfig, CanonicalAsset, etc.
  calculations/
    __init__.py           # Calculation strategy registry
    strategies.py         # weighted_average_irr, portfolio_fee_yield, weighted_annualized_fee
  eligibility/
    __init__.py           # Eligibility engine
    engine.py             # check_eligibility(asset, rules) -> (bool, list[str])
  covenants/
    __init__.py           # Covenant report builder
    builder.py            # build_report(facility, assets) -> CovenantReport
    publisher.py          # Abstract publisher + DB implementation
  db/
    __init__.py           # DB setup
    connection.py         # SQLite in-memory or file-based engine
    models.py             # SQLAlchemy ORM models: CovenantRecord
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

#### 2. Asset Normaliser
- **File**: `backend/lib/facilities/models.py` + inline normalisation in `builder.py`
- **What**: `CanonicalAsset` Pydantic model with fields: `external_id`, `status`, `is_eligible`, `outstanding_amount`, `interest_rate_percentage`, etc.
- **Pattern**: For each raw asset, iterate the facility's `field_map` and extract values. Handle case normalisation for string fields.

#### 3. Eligibility Engine (`backend/lib/eligibility/`)
- **File**: `backend/lib/eligibility/engine.py`
- **What**: `check_eligibility(raw_asset: dict, rules: list[dict]) -> (bool, list[str])`
- **Pattern**: Iterate rules. For each rule:
  - If `required: true` and field is missing/null → fail.
  - If `expected` is provided, compare value (case-insensitive if specified).
  - Collect all failure reasons.
- **Notes**: Returns `(True, [])` if all pass, else `(False, [reason1, reason2, ...])`.

#### 4. Calculation Strategies (`backend/lib/calculations/`)
- **File**: `backend/lib/calculations/strategies.py`
- **What**: Three functions:
  - `weighted_average_irr(assets: list[CanonicalAsset]) -> float`
    - `Σ(outstanding_amount × interest_rate_percentage) / Σ(outstanding_amount)`
  - `portfolio_fee_yield(assets: list[CanonicalAsset]) -> float`
    - For each asset: `fee_yield = (total_fee_amount / total_principal_amount) × (365 / tenor_days)`
    - `tenor_days = (due_date - created_at).days`
    - `Σ(outstanding_principal_amount × fee_yield) / Σ(outstanding_principal_amount)`
  - `weighted_annualized_fee(assets: list[CanonicalAsset]) -> float`
    - For each asset: `annualized_fee = fee_percentage × (12 / repayment_months)`
    - `repayment_months = months_between(origination_date, maturity_date)`
    - `Σ(outstanding_amount × annualized_fee) / Σ(outstanding_amount)`
- **Pattern**: Pure functions. Accept list of canonical assets, return float.
- **Notes**: Use `datetime` for date math. Round to 2 decimal places at the end.

#### 5. Covenant Report Builder (`backend/lib/covenants/`)
- **File**: `backend/lib/covenants/builder.py`
- **What**: `build_report(facility_id: str, raw_assets: list[dict]) -> CovenantReport`
- **Steps**:
  1. Look up facility config from registry.
  2. Initialise `included = []`, `excluded = []`.
  3. For each raw asset:
     - Normalise to `CanonicalAsset`.
     - Run eligibility engine.
     - If pass → append to `included`.
     - If fail → append `ExcludedAsset` to `excluded`.
  4. If `included` is empty → `effective_rate = 0.0`.
  5. Else → call calculation strategy, round to 2 decimal places.
  6. Compare against threshold → `COMPLIANT` or `BREACH`.
  7. Build and return `CovenantReport`.

#### 6. Publisher / Storage (`backend/lib/covenants/publisher.py` + `backend/lib/db/`)
- **File**: `backend/lib/covenants/publisher.py`, `backend/lib/db/connection.py`, `backend/lib/db/models.py`
- **What**:
  - `AbstractPublisher` protocol with `publish(report: CovenantReport) -> str` (returns id).
  - `DatabasePublisher` implementation using SQLAlchemy + SQLite.
  - `CovenantRecord` ORM model: `id`, `facility_id`, `computed_at`, `effective_rate`, `status`, `threshold`, `summary_json`, `included_assets_json`, `excluded_assets_json`.
- **Pattern**: Abstract interface so a `SmartContractPublisher` can be dropped in later.
- **Notes**: SQLite is fine for the challenge. Use `JSON` columns or separate tables for included/excluded lists.

#### 7. FastAPI Route (main.py)
- **File**: main.py
- **What**: Update `compute_covenant` to:
  - Accept `facilityId: str` and `request_body: list[dict]`.
  - Validate `facilityId` against registry keys.
  - Call `build_report(facilityId, request_body)`.
  - Call `publisher.publish(report)`.
  - Return report with 201 status.
- **Pattern**: Keep route thin — delegate to builder and publisher.

### Dependencies & Order
1. Define facility registry and models first.
2. Implement eligibility engine.
3. Implement calculation strategies.
4. Implement report builder (combines 1–3).
5. Implement DB layer and publisher.
6. Wire into FastAPI route.
7. Add sample data files for testing.

### Testability Assessment
- **Unit tests**: Feasible. Test each calculation strategy with known inputs/outputs. Test eligibility engine with edge cases. Test builder end-to-end with sample JSON.
- **Integration tests**: Feasible. Spin up FastAPI `TestClient`, POST sample payloads, assert response shapes and DB state.
- **Test directory**: `backend/tests/` with `test_calculations.py`, `test_eligibility.py`, `test_api.py`.

### Rollback
- New endpoint, rollback is just reverting the route code. DB table can be dropped or left empty.

---

**Plan saved to plan-post-covenant.md.**

**Review Part 1 above** — do the behavioral expectations capture the correct behavior? Any edge cases missing? Any risks you're not comfortable with? Any open questions you can answer?

Skip Part 2 — that's for the Software Engineer.

Once you're happy with Part 1, you can hand this to the Software Engineer to implement.

Made changes.

User: what libraries should i use just for non io work?

GitHub Copilot: For the non-IO parts (calculations, eligibility, models, registry), you need almost nothing beyond the standard library:

| Concern | Library | Why |
|---------|---------|-----|
| Data models & validation | **Pydantic** | Already pulled in by FastAPI. Use for `CanonicalAsset`, `CovenantReport`, `FacilityConfig`. |
| Date parsing (mixed formats) | **`python-dateutil`** | Facility B uses ISO 8601, Facility C uses `dd/mm/yyyy`. `dateutil.parser` handles both without custom `strptime` patterns. |
| Financial precision | **`decimal.Decimal`** (stdlib) | Avoids float rounding errors in rate calculations. |

Everything else — the eligibility engine, calculation strategies, facility registry, and report builder — is pure Python with no dependencies.

So your `requirements.txt` only needs one *additional* line for non-IO work:

```txt
python-dateutil>=2.9.0
```

(And you already have `fastapi` which brings in `pydantic` and `starlette`.)

User: no standard library that coud work for the date parsing?

GitHub Copilot: Yes. You can do it with the standard library, but you'll need a small helper because Facility C uses `dd/mm/yyyy` and Facility B's `created_at` has timezone offsets.

Here's the minimal helper:

```python
from datetime import datetime

def parse_date(date_str: str) -> datetime:
    # Facility C: dd/mm/yyyy
    if "/" in date_str:
        return datetime.strptime(date_str, "%d/%m/%Y")
    
    # Facility B created_at with timezone offset, and Facility A/C ISO dates
    try:
        return datetime.fromisoformat(date_str)
    except ValueError:
        # Python < 3.11 fallback: strip +00:00 offset
        if "+" in date_str:
            date_str = date_str.split("+")[0]
        return datetime.fromisoformat(date_str)
```

That's it. No `python-dateutil` needed.

**What this covers:**
- `2024-06-25` (Facility A) → `fromisoformat`
- `2023-07-22T13:52:25+00:00` (Facility B) → `fromisoformat` (or fallback split on `+`)
- `2025-07-28` (Facility B `due_date`) → `fromisoformat`
- `31/01/2025` (Facility C) → `strptime("%d/%m/%Y")`

**Trade-off:** You lose `dateutil`'s "guess any format" robustness. But since you know exactly which originator sends which format, explicit parsing per facility is actually clearer and more maintainable. If a fourth originator shows up with a new format, you add one more branch.

So your `requirements.txt` stays at just `fastapi` and `uvicorn`.