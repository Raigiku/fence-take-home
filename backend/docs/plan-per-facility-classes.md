# Implementation Plan: Per-Facility Classes (Replace Generic Engine)

## Goal

Replace the generic rule engine (`EligibilityRule` + `check_eligibility`) and generic parser (`FacilityAssetParser` + `field_map`/`proprietary_fields`) with three explicit per-facility classes. Each class owns its own parsing, eligibility, and calculation logic — no config-driven indirection, no generic engines.

---

## Part 1: For Human Review

### Core Behavior
- Each facility (A, B, C) gets its own class that knows how to parse raw assets, check eligibility, and compute the effective rate
- The generic `EligibilityRule` model, `check_eligibility` function, `FacilityConfig`, `FacilityAssetParser`, and `CALCULATION_STRATEGIES` dict all go away
- The `FacilityProvider` protocol changes: instead of returning a `FacilityConfig` dataclass, it returns a `Facility` instance
- The `ParsedAsset` model stays — it's still the common shape that calculation strategies read from
- The `CovenantReport` model stays — it's the output shape
- The `builder.py` orchestration stays, but simplified: it calls `facility.parse_asset()` and `facility.check_eligibility()` instead of passing config + parser + rules

### Edge Cases
- Facility B's `outstanding_principal_amount > 0` check is now explicit code, not a `required=True` rule that only checks for non-null
- Facility A's `loan_status` normalization (lowercase) is now explicit code in the Educa class, not a special case in the generic parser
- Facility B's `outstanding_amount` remapping from `outstanding_principal_amount` is now explicit code, not a `field_map` entry

### Risks
- **Test coverage gap** — the existing parser and eligibility tests test the generic engine. We need new per-facility tests. The old tests will be deleted along with the code they test.
- **Calculation strategies** — currently standalone functions. They stay as-is but get called directly from each facility class instead of being looked up from a dict.

### Open Questions
- Calculation functions are inlined into each facility class as the `calculate_rate()` method, since each one reads facility-specific `proprietary_data` fields that only its own `parse_asset()` produces. They're not truly generic — each is coupled to one facility's data shape.

### What This Does NOT Do
- Does not change the REST API surface (endpoints, request/response shapes)
- Does not change `CovenantReport`, `ExcludedAsset`, `CovenantSummary` models
- Does not change the `CovenantPublisher` or `InMemoryCovenantPublisher`
- Does not change the `DataStorage` interface or `InMemoryDataStorage`
- Does not change the `ComputeCovenantService` or `ListCovenantsService` orchestration logic (only the dependencies they receive)

---

## Part 2: Technical Plan (for AI agents)

### Reference Implementations

The current `FacilityAssetParser.parse()` method in `lib/parsing/parser.py` and `check_eligibility()` in `lib/eligibility/engine.py` are the reference for what each facility class must replicate — but with facility-specific logic instead of config-driven generic logic.

The calculation functions in `lib/calculations/strategies.py` are the reference for each facility's `calculate_rate()` method. Each function will be inlined into its respective facility class since they read facility-specific `proprietary_data` fields.

### New `Facility` Protocol

**File**: `lib/facilities/protocol.py` (new)

```python
from typing import Any, Protocol
from lib.covenants.models import CovenantStatus, ExcludedAsset
from lib.parsing.models import ParsedAsset

class Facility(Protocol):
    id: str
    name: str
    threshold: float

    def parse_asset(self, raw: dict[str, Any]) -> ParsedAsset: ...
    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]: ...
    def calculate_rate(self, assets: list[ParsedAsset]) -> float: ...
```

### Three Facility Implementations

#### 1. `EducaFacility` (Facility A — ISA / Education Loans)

**File**: `lib/facilities/educa.py` (new)

- **`id`**: `"facility-a"`
- **`name`**: `"Educa Capital I (ISA / Education Loans)"`
- **`threshold`**: `22.0`
- **`parse_asset()`**: Extract `external_id`, `status` (lowercased), `is_eligible`, `outstanding_amount` (float), `amount` (float) from raw dict. Put `interest_rate_percentage` and `loan_status` (lowercased) into `proprietary_data`.
- **`check_eligibility()`**: Explicit checks:
  - `status` must be `"open"` (case-insensitive)
  - `is_eligible` must be `True`
  - `loan_status` must be `"current"` (case-insensitive, read from `proprietary_data`)
  - `interest_rate_percentage` must not be `None` (read from `proprietary_data`)
- **`calculate_rate()`**: Inline the `weighted_average_irr` calculation. Reads `interest_rate_percentage` from `proprietary_data`. Uses `Decimal` for precision, rounds to 2 decimal places.

#### 2. `PayEarlyFacility` (Facility B — Earned Wage Access)

**File**: `lib/facilities/payearly.py` (new)

- **`id`**: `"facility-b"`
- **`name`**: `"PayEarly US (Earned Wage Access)"`
- **`threshold`**: `3.0`
- **`parse_asset()`**: Extract `external_id`, `status` (lowercased), `is_eligible`, `outstanding_amount` (from `outstanding_principal_amount`, float), `amount` (float). Put `outstanding_principal_amount`, `total_principal_amount`, `total_fee_amount`, `created_at`, `due_date` into `proprietary_data`.
- **`check_eligibility()`**: Explicit checks:
  - `status` must be `"performing"` (case-insensitive)
  - `is_eligible` must be `True`
  - `outstanding_amount` must not be `None` and must be `> 0`
- **`calculate_rate()`**: Inline the `portfolio_fee_yield` calculation. Reads `total_fee_amount`, `total_principal_amount`, `created_at`, `due_date` from `proprietary_data`. Uses `Decimal` for precision, rounds to 2 decimal places.

#### 3. `NominaFacility` (Facility C — Salary Advance)

**File**: `lib/facilities/nomina.py` (new)

- **`id`**: `"facility-c"`
- **`name`**: `"Nomina Express I (Salary Advance)"`
- **`threshold`**: `5.0`
- **`parse_asset()`**: Extract `external_id`, `status` (lowercased), `is_eligible`, `outstanding_amount` (float), `amount` (float). Put `fee_percentage`, `origination_date`, `maturity_date` into `proprietary_data`.
- **`check_eligibility()`**: Explicit checks:
  - `status` must be `"active"` (case-insensitive)
  - `is_eligible` must be `True`
  - `outstanding_amount` must not be `None` and must be `> 0`
- **`calculate_rate()`**: Inline the `weighted_annualized_fee` calculation. Reads `fee_percentage`, `origination_date`, `maturity_date` from `proprietary_data`. Uses `Decimal` for precision, rounds to 2 decimal places.

### Registry Update

**File**: `lib/facilities/registry.py` (modify)

Replace the `FACILITIES` dict of `FacilityConfig` objects with a dict of `Facility` instances:

```python
from lib.facilities.educa import EducaFacility
from lib.facilities.payearly import PayEarlyFacility
from lib.facilities.nomina import NominaFacility

FACILITIES: dict[str, Facility] = {
    "facility-a": EducaFacility(),
    "facility-b": PayEarlyFacility(),
    "facility-c": NominaFacility(),
}
```

### Provider Update

**File**: `lib/facilities/provider.py` (modify)

- `FacilityProvider` protocol: return type changes from `FacilityConfig | None` to `Facility | None` and `list[FacilityConfig]` to `list[Facility]`
- `InMemoryFacilityProvider`: same logic, just typed against `Facility` instead of `FacilityConfig`

### Builder Simplification

**File**: `lib/covenants/builder.py` (modify)

- `build_report()` changes: instead of looking up `CALCULATION_STRATEGIES[facility.calculation_strategy]`, call `facility.calculate_rate(parsed_assets)`
- `parse_and_filter_assets()` changes: instead of `parser.parse(raw, facility)` + `check_eligibility(parsed, facility.eligibility_rules)`, call `facility.parse_asset(raw)` + `facility.check_eligibility(parsed)`
- Remove imports of `AssetParser`, `FacilityAssetParser`, `check_eligibility`, `CALCULATION_STRATEGIES`, `FacilityConfig`
- Add import of `Facility` protocol

### Service Updates

**File**: `apps/rest_api/covenants/compute/service.py` (modify)

- Remove `AssetParser` from constructor and `parse_and_filter_assets` call
- The service no longer needs an `asset_parser` dependency — the `Facility` handles parsing
- `ComputeCovenantService.__init__` changes from `(facility_provider, asset_parser, publisher)` to `(facility_provider, publisher)`

**File**: `apps/rest_api/covenants/compute/router.py` (modify)

- Remove `asset_parser` from dependency wiring
- Update `ComputeCovenantService` constructor call

**File**: `apps/rest_api/dependencies.py` (modify)

- Remove `asset_parser = FacilityAssetParser()` line
- Remove `from lib.parsing.parser import FacilityAssetParser` import

### Files to Delete

- `lib/facilities/models.py` — `EligibilityRule` and `FacilityConfig` are replaced by per-facility classes
- `lib/parsing/parser.py` — `AssetParser` protocol and `FacilityAssetParser` are replaced by per-facility `parse_asset()` methods
- `lib/eligibility/engine.py` — `check_eligibility` is replaced by per-facility `check_eligibility()` methods
- `lib/calculations/strategies.py` — `weighted_average_irr`, `portfolio_fee_yield`, `weighted_annualized_fee`, and `CALCULATION_STRATEGIES` are replaced by per-facility `calculate_rate()` methods

### Files to Keep (with modifications)

- `lib/parsing/models.py` → Keep `ParsedAsset` as-is. It's still the common shape.
- `lib/covenants/builder.py` → Simplify (see above)
- `lib/covenants/models.py` → No changes
- `lib/covenants/publisher.py` → No changes
- `lib/covenants/in_memory_publisher.py` → No changes
- `lib/errors.py` → No changes

### Test Updates

**Delete**:
- `tests/lib/eligibility/test_engine.py` — tests the generic engine that's being removed
- `tests/lib/parsing/test_parser.py` — tests the generic parser that's being removed
- `tests/lib/facilities/test_provider.py` — needs rewrite for new `Facility` protocol

**Create**:
- `tests/lib/facilities/test_educa.py` — tests for `EducaFacility.parse_asset()`, `.check_eligibility()`, `.calculate_rate()`
- `tests/lib/facilities/test_payearly.py` — tests for `PayEarlyFacility`
- `tests/lib/facilities/test_nomina.py` — tests for `NominaFacility`
- `tests/lib/facilities/test_provider.py` — rewrite for `Facility` protocol

### Dependencies & Order

1. Create `lib/facilities/protocol.py` (the `Facility` protocol)
2. Create `lib/facilities/educa.py`, `payearly.py`, `nomina.py` (the three implementations)
3. Update `lib/facilities/registry.py` (new FACILITIES dict)
4. Update `lib/facilities/provider.py` (new types)
5. Update `lib/covenants/builder.py` (use `Facility` instead of `FacilityConfig` + `AssetParser` + `check_eligibility`)
6. Update `apps/rest_api/covenants/compute/service.py` (remove `AssetParser` dependency)
7. Update `apps/rest_api/covenants/compute/router.py` (remove `asset_parser` wiring)
8. Update `apps/rest_api/dependencies.py` (remove `asset_parser`)
9. Delete `lib/facilities/models.py`, `lib/parsing/parser.py`, `lib/eligibility/engine.py`
10. Update `lib/facilities/__init__.py` exports
11. Delete old tests, create new per-facility tests
12. Run all tests, verify end-to-end with sample data

### Testability Assessment

- **Unit tests**: Each facility class is independently testable — `parse_asset()`, `check_eligibility()`, and `calculate_rate()` are all pure functions/methods. Test with sample data from `data/` directory.
- **Integration tests**: The `ComputeCovenantService` can be tested end-to-end by injecting a `Facility` instance and verifying the full pipeline produces correct `CovenantReport` objects.
- **Calculation logic**: Each facility's `calculate_rate()` method inlines its calculation. The logic is identical to the current standalone functions — just moved into the class.

### Rollback

This is a significant refactoring. If something goes wrong:
- The deleted files (`models.py`, `parser.py`, `engine.py`) can be restored from git
- The old `FacilityConfig`-based flow can be re-activated by reverting `builder.py`, `service.py`, `router.py`, `dependencies.py`, `registry.py`, and `provider.py`
- The new facility class files can be deleted without affecting anything else