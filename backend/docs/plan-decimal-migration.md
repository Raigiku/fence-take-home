# Implementation Plan: Migrate Float Calculations to Decimal

## Goal

Replace all `float`-based financial calculations with `Decimal` throughout the Fence backend to eliminate floating-point rounding errors in covenant rate computations, threshold comparisons, and on-chain rate encoding.

---

## Part 1: For Human Review

> Review this section and approve, adjust, or add items. Skip Part 2 — that's for the AI.

### Core Behavior

- All financial calculations (rates, amounts, thresholds, fees) will use `Decimal` instead of `float`, eliminating binary floating-point rounding errors
- The `calculate_rate()` method on each facility will return `Decimal` instead of `float`
- All model fields holding financial values (`effective_rate`, `threshold`, `outstanding_amount`, `amount`, `on_chain_rate`, `rate`) will change from `float` to `Decimal`
- The `parse_asset()` methods will store parsed monetary values as `Decimal` instead of `float` — including inside `proprietary_data` (e.g. `interest_rate_percentage`, `fee_percentage`, `total_principal_amount`, `total_fee_amount`)
- The smart contract anchor will convert `Decimal` → `int` for on-chain storage (already does `rate × 1e18`)
- The REST API will serialize `Decimal` values as **strings** in JSON (e.g. `"0.1929"` instead of `0.1929`) for full precision, and deserialize strings back to `Decimal` on input

### Edge Cases

- Given a `Decimal` rate of `0.1929`, the API should return `"19.29"` (percentage scale, as a string) — preserves full precision
- Given an empty asset list, `calculate_rate()` should return `Decimal("0")` instead of `0.0`
- Given `None` monetary values in raw data, `to_decimal()` already handles this correctly — no change needed
- Given the smart contract anchor, `rate_uint256 = int(rate * RATE_SCALE)` must work with `Decimal` — it does, since `Decimal` supports `int()` conversion
- Given the `_hash_report()` function, `effective_rate` and `threshold` are serialized to JSON — `Decimal` will be converted to `str` for JSON serialization
- Given incoming JSON request bodies with numeric fields, the API must parse them into `Decimal` (not `float`) to maintain precision end-to-end

### Error Handling

- When `Decimal` conversion fails (invalid input), `to_decimal()` already returns `None` — no change needed
- When division by zero occurs in `calculate_rate()`, the existing guard (`if denominator == Decimal("0")`) already handles it — will be kept
- When JSON serialization encounters `Decimal`, it will raise `TypeError` — must add a custom JSON encoder that serializes `Decimal` as `str`, and a custom decoder that deserializes numeric strings back to `Decimal`

### Risks

- **Breaking change to `CovenantReport` and `ParsedAsset` models**: Any code that does arithmetic on `effective_rate` or `threshold` with `float` assumptions will break. Impact: medium — all consumers are internal.
- **JSON serialization**: `json.dumps()` cannot serialize `Decimal` natively. Must add a custom JSON encoder that converts `Decimal` → `str` and a decoder that converts `str` → `Decimal`. Impact: low — a single encoder/decoder pair handles all serialization points.
- **Smart contract anchor float multiplication**: `int(report.effective_rate * self.RATE_SCALE)` currently uses float math. Switching to `Decimal` actually *improves* precision here. Impact: positive.
- **Test changes**: All tests using `pytest.approx()` with float tolerances will need updating to use `Decimal` comparisons. Impact: medium — many test files affected.

### Decisions

- **Decimal serialization**: `Decimal` values will be serialized as **strings** in JSON (e.g., `"0.1929"` instead of `0.1929`). This preserves full precision. A custom JSON encoder/decoder pair will handle this automatically.
- **proprietary_data migration**: All monetary/rate values inside `proprietary_data` will also be stored as `Decimal` (e.g. `interest_rate_percentage`, `fee_percentage`, `total_principal_amount`, `total_fee_amount`). This ensures end-to-end consistency — no `float` anywhere in the pipeline.

### What This Does NOT Do

- Does not change the Solidity contract or on-chain storage format
- Does not change the OpenAPI spec (response shapes stay the same)
- Does not add database persistence (still in-memory)
- Does not change the `months_between()` or `parse_date()` helpers (they return `int`/`datetime` — no float issue)

---

## Part 2: Technical Plan (for AI agents — human can skip)

### Reference Implementations

The `calculate_rate()` methods in all three facilities already use `Decimal` internally for the computation — they just convert back to `float` at the end. The pattern to follow is:

- `lib/facilities/internal/educa.py:87-107` — uses `Decimal` for numerator/denominator, then `float(result.quantize(...))` at the end
- `lib/facilities/internal/payearly.py:93-128` — same pattern
- `lib/facilities/internal/nomina.py:85-115` — same pattern

The `to_decimal()` helper in `lib/facilities/helpers.py:8-15` is already the canonical conversion function.

### Changes

#### 1. Models — `lib/facilities/models.py`

- **File**: `backend/lib/facilities/models.py`
- **What**: Change `ParsedAsset.outstanding_amount` and `ParsedAsset.amount` from `float | None` to `Decimal | None`. Add `from decimal import Decimal` import. Document that monetary/rate values in `proprietary_data` (e.g. `interest_rate_percentage`, `fee_percentage`, `total_principal_amount`, `total_fee_amount`) will now be `Decimal | None` instead of `float | None`.
- **Pattern**: Follow existing `@dataclass(frozen=True)` pattern.
- **Notes**: This is the foundational change. Everything else depends on it.

#### 2. Models — `lib/covenants/models.py`

- **File**: `backend/lib/covenants/models.py`
- **What**: Change `AnchorReceipt.on_chain_rate` from `float` to `Decimal`. Change `OnChainCovenant.rate` from `float` to `Decimal`. Change `CovenantReport.effective_rate` and `CovenantReport.threshold` from `float` to `Decimal`. Add `from decimal import Decimal` import.
- **Pattern**: Follow existing `@dataclass(frozen=True)` pattern.
- **Notes**: These are the core domain model types. All downstream consumers must be updated.

#### 3. Facility Protocol — `lib/facilities/facility.py`

- **File**: `backend/lib/facilities/facility.py`
- **What**: Change `threshold: float` to `threshold: Decimal`. Change `calculate_rate()` return type from `float` to `Decimal`. Update docstring to say "Returns the rate in decimal (0–1) scale as a Decimal". Add `from decimal import Decimal` import.
- **Pattern**: Follow existing `Protocol` pattern.
- **Notes**: This is the contract that all facilities implement.

#### 4. Educa Facility — `lib/facilities/internal/educa.py`

- **File**: `backend/lib/facilities/internal/educa.py`
- **What**:
  - Change `threshold: float = 0.22` to `threshold: Decimal = Decimal("0.22")`
  - In `parse_asset()`: Change `outstanding_amount = float(outstanding_amount)` to `outstanding_amount = to_decimal(outstanding_amount)`. Same for `amount`. Change `interest_rate = float(interest_rate) / 100.0` to `interest_rate = to_decimal(interest_rate) / Decimal("100")` — this stores the rate as `Decimal` in `proprietary_data["interest_rate_percentage"]`.
  - In `calculate_rate()`: Remove the `float()` conversion at the end. Return `result.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)` directly as `Decimal`.
  - In `check_eligibility()`: No changes needed — `interest_rate is None` check still works with `Decimal | None`.
- **Pattern**: Already uses `Decimal` internally — just remove the `float()` wrapper and change types.
- **Notes**: The `to_decimal()` helper already exists and handles `None` gracefully. The `proprietary_data["interest_rate_percentage"]` value is now `Decimal` instead of `float`.

#### 5. PayEarly Facility — `lib/facilities/internal/payearly.py`

- **File**: `backend/lib/facilities/internal/payearly.py`
- **What**:
  - Change `threshold: float = 0.03` to `threshold: Decimal = Decimal("0.03")`
  - In `parse_asset()`: Change `outstanding_amount = float(outstanding_amount)` to `outstanding_amount = to_decimal(outstanding_amount)`. Same for `amount`. Store `total_principal_amount` and `total_fee_amount` as `Decimal` in `proprietary_data` using `to_decimal()` — e.g. `"total_principal_amount": to_decimal(raw.get("total_principal_amount"))` instead of `raw.get("total_principal_amount")`.
  - In `calculate_rate()`: Remove the `float()` conversion. Return `Decimal` directly.
  - In `check_eligibility()`: The `asset.outstanding_amount <= 0` comparison works with `Decimal` — no change needed (the `None` check is already before it).
- **Pattern**: Same as Educa.
- **Notes**: The `proprietary_data` dict will now hold `Decimal` values for monetary fields (`total_principal_amount`, `total_fee_amount`). The `outstanding_principal_amount` field in `proprietary_data` should also be stored as `Decimal` via `to_decimal()`.

#### 6. Nomina Facility — `lib/facilities/internal/nomina.py`

- **File**: `backend/lib/facilities/internal/nomina.py`
- **What**:
  - Change `threshold: float = 0.05` to `threshold: Decimal = Decimal("0.05")`
  - In `parse_asset()`: Change `outstanding_amount = float(outstanding_amount)` to `outstanding_amount = to_decimal(outstanding_amount)`. Same for `amount`. Change `fee_percentage = float(fee_percentage) / 100.0` to `fee_percentage = to_decimal(fee_percentage) / Decimal("100")` — this stores the rate as `Decimal` in `proprietary_data["fee_percentage"]`.
  - In `calculate_rate()`: Remove the `float()` conversion. Return `Decimal` directly.
  - In `check_eligibility()`: The `asset.outstanding_amount <= 0` comparison works with `Decimal` — no change needed.
- **Pattern**: Same as Educa.
- **Notes**: Same pattern as Educa for the percentage conversion. The `proprietary_data["fee_percentage"]` value is now `Decimal` instead of `float`.

#### 7. Builder — `lib/covenants/builder.py`

- **File**: `backend/lib/covenants/builder.py`
- **What**:
  - Change `effective_rate = 0.0` to `effective_rate = Decimal("0")` in the empty-assets case.
  - Add `from decimal import Decimal` import.
  - The `facility.calculate_rate(parsed_assets)` call now returns `Decimal` — no change needed to the call itself.
  - The comparison `effective_rate < facility.threshold` works with `Decimal` — no change needed.
- **Pattern**: Follow existing builder pattern.
- **Notes**: Minimal change — just the `0.0` → `Decimal("0")`.

#### 8. Smart Contract Anchor — `lib/covenants/internal/anchor_smart_contract.py`

- **File**: `backend/lib/covenants/internal/anchor_smart_contract.py`
- **What**:
  - Change `rate_uint256 = int(report.effective_rate * self.RATE_SCALE)` — since `report.effective_rate` is now `Decimal`, this becomes `rate_uint256 = int(report.effective_rate * self.RATE_SCALE)`. `Decimal * int` returns `Decimal`, and `int(Decimal)` works. No actual code change needed, but the precision improves.
  - Change `on_chain_rate=report.effective_rate` — now passes `Decimal` instead of `float`. The `AnchorReceipt` model already changed to accept `Decimal`.
  - In `get_covenant()`: Change `rate=rate_uint256 / self.RATE_SCALE` to `rate=Decimal(rate_uint256) / Decimal(str(self.RATE_SCALE))` for precision. This ensures the on-chain read also uses `Decimal`.
  - In `_hash_report()`: The `effective_rate` and `threshold` fields are now `Decimal`. Use `str()` for deterministic hashing: `"effective_rate": str(report.effective_rate)`, `"threshold": str(report.threshold)`. This ensures the hash is reproducible and doesn't depend on float representation.
  - Add `from decimal import Decimal` import.
- **Pattern**: Use `Decimal` for all rate arithmetic, convert to `int` only for on-chain encoding, use `str()` for JSON hashing.
- **Notes**: The `RATE_SCALE = 10**18` is an `int` — `Decimal * int` works natively. Using `str()` for hashing is more deterministic than `float()` since `str(Decimal("0.1929"))` is always `"0.1929"` while `float(Decimal("0.1929"))` could introduce representation noise.

#### 9. No-Op Anchor — `lib/covenants/internal/anchor_noop.py`

- **File**: `backend/lib/covenants/internal/anchor_noop.py`
- **What**: Change `on_chain_rate=0.0` to `on_chain_rate=Decimal("0")` in the `anchor()` method. Add `from decimal import Decimal` import.
- **Pattern**: Follow the `AnchorReceipt` model change.
- **Notes**: Trivial change.

#### 10. JSON Encoder/Decoder — `lib/serialization.py` (NEW FILE)

- **File**: `backend/lib/serialization.py` (new file)
- **What**: Create a custom JSON encoder that serializes `Decimal` values as strings (e.g., `Decimal("0.1929")` → `"0.1929"`), and a custom decoder hook that deserializes numeric strings back to `Decimal` where appropriate. This ensures full precision round-tripping.
- **Pattern**: Subclass `json.JSONEncoder`, override `default()` to handle `Decimal`. Create a paired `object_hook` for decoding.
- **Notes**: This encoder will be used by the REST API routers and the `_hash_report()` function. The decision is to serialize `Decimal` as **strings** in JSON to preserve full precision. Example:
  ```python
  class DecimalEncoder(json.JSONEncoder):
      def default(self, obj: Any) -> Any:
          if isinstance(obj, Decimal):
              return str(obj)
          return super().default(obj)
  ```
  The decoder needs care — it should only convert strings to `Decimal` for known monetary/rate fields, not all strings. Consider using a field-level approach in the API routers instead of a global decoder hook.

#### 11. REST API — Compute Router — `apps/rest_api/covenants/compute/router.py`

- **File**: `backend/apps/rest_api/covenants/compute/router.py`
- **What**: In `_report_to_dict()`, change `round(report.effective_rate * 100, 2)` to `str((report.effective_rate * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))` — serializing as a string for full precision. Same for `round(report.threshold * 100, 2)` → `str(...)`. Same for `round(report.anchor_receipt.on_chain_rate * 100, 2)` → `str(...)`. Add `from decimal import Decimal, ROUND_HALF_UP` import.
- **Pattern**: Use `Decimal` arithmetic, then convert to `str` at the JSON boundary.
- **Notes**: The JSON output changes from `"effectiveRate": 19.29` to `"effectiveRate": "19.29"`. This is a breaking API change — clients must parse strings instead of numbers for these fields.

#### 12. REST API — List Service — `apps/rest_api/covenants/list/service.py`

- **File**: `backend/apps/rest_api/covenants/list/service.py`
- **What**: Same changes as compute router — in `_report_to_dict()` and `_on_chain_covenant_to_dict()`, replace `round(x * 100, 2)` with `str((x * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))`. Add `from decimal import Decimal, ROUND_HALF_UP` import.
- **Pattern**: Same as compute router — `Decimal` arithmetic, then `str` at the JSON boundary.
- **Notes**: This is the other serialization boundary. Same breaking API change — rate/threshold fields become strings.

#### 13. Tests — Facility test files

- **Files**:
  - `backend/tests/lib/facilities/test_educa.py`
  - `backend/tests/lib/facilities/test_payearly.py`
  - `backend/tests/lib/facilities/test_nomina.py`
- **What**:
  - Change all `ParsedAsset` construction to use `Decimal` for `outstanding_amount`, `amount`, and `proprietary_data` monetary fields (e.g., `outstanding_amount=Decimal("4875.0")` instead of `outstanding_amount=4875.0`, `interest_rate_percentage=Decimal("0.2086")` instead of `0.2086`).
  - Change `pytest.approx(0.2086)` to direct `Decimal` comparisons where possible, or keep `pytest.approx` which works with `Decimal`.
  - Change `0.0` assertions to `Decimal("0")` where `calculate_rate()` now returns `Decimal`.
  - Update `_make_raw()` helpers — they create dicts that get parsed by `parse_asset()`, so the raw values stay as numbers/strings (the parsing functions convert them).
- **Pattern**: Use `Decimal` literals in assertions.
- **Notes**: `pytest.approx` works with `Decimal` in Python 3.9+.

#### 14. Tests — Builder test

- **File**: `backend/tests/lib/covenants/test_builder.py`
- **What**: Change `FakeFacility.threshold` from `float = 0.10` to `Decimal = Decimal("0.10")`. Change `FakeFacility._rate` from `float` to `Decimal`. Update assertions that compare `effective_rate` and `threshold` to use `Decimal`. Add `from decimal import Decimal` import.

#### 15. Tests — Integration test

- **File**: `backend/tests/integration/test_compute_pipeline.py`
- **What**: Update assertions like `assert report.effective_rate > 0` and `assert report.threshold > 0` — these work with `Decimal` already. Update `assert persisted.anchor_receipt.on_chain_rate == report.effective_rate` — this now compares `Decimal` to `Decimal`. No changes needed for most assertions.

### Dependencies & Order

1. **Models first** (`ParsedAsset`, `CovenantReport`, `AnchorReceipt`, `OnChainCovenant`) — everything depends on these types
2. **Facility protocol** (`Facility`) — defines the contract
3. **Helpers** (`to_decimal`) — already done, no change needed
4. **Facility implementations** (Educa, PayEarly, Nomina) — implement the new contract
5. **Builder** — uses `calculate_rate()` return value
6. **Anchors** (smart contract, no-op) — consume `Decimal` rates
7. **JSON encoder/decoder** (`lib/serialization.py`) — new file for Decimal-aware JSON serialization
8. **REST API** (compute router, list service) — serialization boundary, convert `Decimal` → `str`
9. **Tests** — update to match new types

### Testability Assessment

- **Unit tests**: Feasible — all existing unit tests can be updated to use `Decimal` assertions. The test infrastructure (pytest fixtures, `_make_raw()` helpers) is already well-structured.
- **Integration tests**: Feasible — the integration test checks `effective_rate > 0` and `on_chain_rate == effective_rate`, both of which work with `Decimal`.

### Rollback

- This is a type migration across the entire codebase. Rolling back means reverting all `Decimal` types back to `float`.
- **API breaking change**: The JSON response format changes — rate/threshold fields go from numbers to strings (e.g., `"effectiveRate": 19.29` → `"effectiveRate": "19.29"`). Rolling back also reverts this API change. If clients have already adapted to string responses, a rollback would break them again.
- Since there's no database and no persistent storage, no data migration is needed.
- The in-memory store holds `Decimal` values after migration. If rolled back to `float`, `float()` conversion on `Decimal` values works fine — no data loss risk.