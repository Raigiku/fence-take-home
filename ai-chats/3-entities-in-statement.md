User: explain what entities exist i nthe problem statement

GitHub Copilot: Based on the problem statement, here are the key entities organized by category:

## Business & Organizational Entities

| Entity | Description |
|--------|-------------|
| **Fence** | The tech-native facility agent providing the Calculation Agency service |
| **Capital Provider** | The lender/investor in the credit facility |
| **Asset Originator** | The originator of assets (loans/advances) — e.g., Educa Capital I, PayEarly US, Nomina Express I |
| **Facility** | A credit facility operated by Fence for a specific Asset Originator (A, B, C) |

## Financial & Domain Entities

| Entity | Description |
|--------|-------------|
| **Asset / Portfolio Asset** | Individual loan or advance (8 per facility in the sample data) |
| **Credit Agreement** | The binding contract between Capital Provider and Asset Originator |
| **Covenant** | A binding term of the Credit Agreement — here, the effective interest rate that must stay below a threshold |
| **Effective Interest Rate** | The computed rate (varies by facility: weighted IRR, fee yield, or annualized fee) |
| **Portfolio Data** | The asset-level data exported by each originator |

## Facility-Specific Entities

| Facility | Asset Class | Key Fields | Rate Type | Threshold |
|----------|-------------|------------|-----------|-----------|
| **Facility A — Educa Capital I** | ISA / Education Loans | `disbursement_amount`, `outstanding_amount`, `interest_rate_percentage`, `loan_status` | Weighted Average Loan IRR | < 22.0% |
| **Facility B — PayEarly US** | Earned Wage Access (EWA) | `total_principal_amount`, `outstanding_principal_amount`, `total_fee_amount`, `created_at`, `due_date` | Portfolio Fee Yield (annualized) | < 3.0% |
| **Facility C — Nomina Express I** | Salary Advance | `advance_amount`, `outstanding_amount`, `fee_percentage`, `origination_date`, `maturity_date` | Weighted Average Annualized Advance Fee | < 5.0% |

## Data & System Entities

| Entity | Description |
|--------|-------------|
| **Asset Data Model** | The schema/fields for portfolio data (varies per facility) |
| **Eligibility Criteria** | Rules filtering which assets are included in the calculation |
| **Covenant Report** | The output: computed rate, status (COMPLIANT/BREACH), included/excluded assets |
| **Smart Contract** | Where the computed rate is published as a source of truth |
| **FastAPI Application** | The system to be built |

## Status & Lifecycle Entities

- **COMPLIANT / BREACH** — Covenant status values
- **Asset statuses** — e.g., `open`, `performing`, `active`, `closed`, `defaulted`, `delinquent`, `written_off`, `settled`, `past_due`
- **Eligibility flags** — `is_eligible` (true/false)

The core tension in the problem is that **Facilities**, **Assets**, and **Calculation Rules** all vary — so the system must be polymorphic enough to handle different data models, eligibility criteria, and rate formulas while producing a standardized **Covenant Report**.

User: is the "Computed effective rate" able to be caluclated from normalized fields that appear for any data ingest? 

GitHub Copilot: No — the **computed effective rate cannot be calculated from a fully normalized, generic set of fields**. Each facility requires facility-specific fields for its calculation.

Here is why:

## Facility-Specific Calculation Fields

| Facility | Required Fields for Rate Calculation | Normalized? |
|----------|--------------------------------------|-------------|
| **A (Educa)** | `outstanding_amount`, `interest_rate_percentage` | ❌ Facility-specific |
| **B (PayEarly)** | `total_principal_amount`, `outstanding_principal_amount`, `total_fee_amount`, `created_at`, `due_date` | ❌ Facility-specific |
| **C (Nomina)** | `outstanding_amount`, `fee_percentage`, `origination_date`, `maturity_date` | ❌ Facility-specific |

## What *Is* Shared

Only these fields appear consistently across all three facilities:
- `external_id`
- `amount`
- `status`
- `is_eligible`
- `days_past_due`

None of these shared fields alone are sufficient to compute the effective rate for any facility.

## What You *Could* Normalize

You could abstract some **concepts** at the architecture level:

| Concept | Facility A | Facility B | Facility C |
|---------|-----------|-----------|-----------|
| Outstanding Principal | `outstanding_amount` | `outstanding_principal_amount` | `outstanding_amount` |
| Rate / Fee | `interest_rate_percentage` | `total_fee_amount` | `fee_percentage` |
| Start Date | `effective_date` | `created_at` | `origination_date` |
| End Date | — | `due_date` | `maturity_date` |

But the **formulas themselves are different**:
- **A**: Simple weighted average of `interest_rate_percentage`
- **B**: Annualized fee yield = `(total_fee / total_principal) × (365 / tenor_days)`
- **C**: Annualized fee = `fee_percentage × (12 / repayment_months)`

## Conclusion

The variability is **both in the data model AND the calculation logic**. This means your system must support:
1. **Per-facility data ingestion schemas** (different fields)
2. **Per-facility calculation engines** (different formulas)
3. **Per-facility eligibility rules** (different status values and conditions)

A purely normalized, one-size-fits-all data model would not work. The architecture needs to be **polymorphic** — e.g., strategy-pattern calculation plugins paired with facility-specific data schemas.

User: what about Covenant status, Summary:, Included assets —, Excluded assets???

GitHub Copilot: Yes — the **report structure** (covenant status, summary, included/excluded lists) can be **fully normalized and generic** across all facilities. Only the *content* inside depends on facility-specific rules.

Here is how each output field maps:

| Output Field | Can It Be Normalized? | How |
|--------------|---------------------|-----|
| **Covenant status** | ✅ Yes | Generic comparison: `rate < threshold ? COMPLIANT : BREACH`. The threshold is just a per-facility config value. |
| **Summary** | ✅ Yes | Pure counts: `total = len(assets)`, `included = len(passed)`, `excluded = total - included`. |
| **Included assets** | ✅ Yes | A list of `external_id` strings. The *eligibility logic* varies, but the output shape is identical. |
| **Excluded assets** | ✅ Yes | A list of `{external_id, reasons[]}` objects. The *reason strings* vary by facility, but the schema is uniform. |

## What This Means for Architecture

You can define **one universal Covenant Report schema** that all facilities produce:

```python
class CovenantReport:
    facility_id: str
    computed_rate: Decimal          # Facility-specific calculation
    rate_unit: str                    # e.g. "percentage"
    threshold: Decimal                # Per-facility config
    status: Literal["COMPLIANT", "BREACH"]
    summary: Summary
    included_assets: list[str]       # external_ids
    excluded_assets: list[ExcludedAsset]

class Summary:
    total_evaluated: int
    total_included: int
    total_excluded: int

class ExcludedAsset:
    external_id: str
    reasons: list[str]                # e.g. ["status mismatch: expected 'open' got 'closed'"]
```

## The Only Facility-Specific Parts

| Layer | What Varies |
|-------|-------------|
| **Ingestion** | Data schema (different field names) |
| **Eligibility Engine** | Rules (status values, field presence checks) |
| **Calculation Engine** | Formula and required fields |
| **Threshold** | Numeric value (22%, 3%, 5%) |

Everything downstream — the report generation, the smart contract storage, the API response format — can be **completely generic**. This is a powerful design insight: you can build a **pluggable pipeline** where only the ingestion and calculation plugins vary, but the reporting layer is shared.