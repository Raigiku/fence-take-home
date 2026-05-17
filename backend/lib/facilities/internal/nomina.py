"""Nomina Express I (Salary Advance) — Facility C implementation."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from lib.facilities.helpers import months_between, parse_date, to_decimal
from lib.facilities.models import ParsedAsset


class NominaFacility:
    """Facility C — Nomina Express I (Salary Advance).

    Parses salary advance assets, checks eligibility, and computes
    the weighted average annualized advance fee.
    """

    id: str = "facility-c"
    name: str = "Nomina Express I (Salary Advance)"
    threshold: Decimal = Decimal("0.05")
    breach_consequence: str = "Originator must reduce the advance ratio below 50% for new advances"

    def parse_asset(self, raw: dict[str, Any]) -> ParsedAsset:
        """Parse a raw Nomina asset into a ParsedAsset.

        Puts fee_percentage, origination_date, maturity_date
        into proprietary_data.
        """
        status = raw.get("status")
        if isinstance(status, str):
            status = status.lower()

        outstanding_amount = raw.get("outstanding_amount")
        if outstanding_amount is not None:
            outstanding_amount = to_decimal(outstanding_amount)

        amount = raw.get("amount")
        if amount is not None:
            amount = to_decimal(amount)

        fee_percentage = raw.get("fee_percentage")
        if fee_percentage is not None:
            fee_percentage = to_decimal(fee_percentage)
            if fee_percentage is not None:
                fee_percentage = fee_percentage / Decimal("100")

        return ParsedAsset(
            external_id=raw.get("external_id") or "",
            status=status,
            is_eligible=raw.get("is_eligible"),
            outstanding_amount=outstanding_amount,
            amount=amount,
            proprietary_data={
                "fee_percentage": fee_percentage,
                "origination_date": raw.get("origination_date"),
                "maturity_date": raw.get("maturity_date"),
            },
        )

    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]:
        """Check whether a Nomina asset meets eligibility criteria.

        Rules:
        - status must be "active" (case-insensitive)
        - is_eligible must be True
        - outstanding_amount must not be None and must be > 0
        """
        reasons: list[str] = []

        if asset.status is None or asset.status.lower() != "active":
            reasons.append(f"status is '{asset.status}' (expected 'active')")

        if asset.is_eligible is not True:
            reasons.append(f"is_eligible is {asset.is_eligible} (expected True)")

        if asset.outstanding_amount is None:
            reasons.append("outstanding_amount is missing or null")
        elif asset.outstanding_amount <= 0:
            reasons.append(f"outstanding_amount is {asset.outstanding_amount} (must be > 0)")

        return len(reasons) == 0, reasons

    def calculate_rate(self, assets: list[ParsedAsset]) -> Decimal:
        """Compute the weighted average annualized advance fee.

        All rates are in decimal (0–1) scale.
        For each eligible asset:
            annualized_fee_i = fee_percentage_i × (12 / repayment_months_i)
            repayment_months_i = months between origination_date and maturity_date

        Effective Rate = Σ(outstanding_amount_i × annualized_fee_i)
                         / Σ(outstanding_amount_i)
        """
        if not assets:
            return Decimal("0")

        numerator = Decimal("0")
        denominator = Decimal("0")

        for asset in assets:
            outstanding = to_decimal(asset.outstanding_amount)
            fee_pct = to_decimal(asset.proprietary_data.get("fee_percentage"))
            origination = parse_date(asset.proprietary_data.get("origination_date"))
            maturity = parse_date(asset.proprietary_data.get("maturity_date"))

            if outstanding is None or fee_pct is None:
                continue
            if origination is None or maturity is None:
                continue

            repayment_months = months_between(origination, maturity)
            if repayment_months == 0:
                continue

            annualized_fee = fee_pct * (Decimal("12") / Decimal(repayment_months))
            numerator += outstanding * annualized_fee
            denominator += outstanding

        if denominator == Decimal("0"):
            return Decimal("0")

        result = numerator / denominator
        return result.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)