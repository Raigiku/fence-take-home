"""Educa Capital I (ISA / Education Loans) — Facility A implementation."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from lib.facilities.helpers import to_decimal
from lib.facilities.models import ParsedAsset


class EducaFacility:
    """Facility A — Educa Capital I (ISA / Education Loans).

    Parses ISA/education loan assets, checks eligibility, and computes
    the weighted average loan IRR.
    """

    id: str = "facility-a"
    name: str = "Educa Capital I (ISA / Education Loans)"
    threshold: Decimal = Decimal("0.22")
    breach_consequence: str = "New disbursements are paused"

    def parse_asset(self, raw: dict[str, Any]) -> ParsedAsset:
        """Parse a raw Educa asset into a ParsedAsset.

        Extracts normalized fields (external_id, status, is_eligible,
        outstanding_amount, amount) and puts facility-specific fields
        (interest_rate_percentage, loan_status) into proprietary_data.
        """
        status = raw.get("status")
        if isinstance(status, str):
            status = status.lower()

        loan_status = raw.get("loan_status")
        if isinstance(loan_status, str):
            loan_status = loan_status.lower()

        outstanding_amount = raw.get("outstanding_amount")
        if outstanding_amount is not None:
            outstanding_amount = to_decimal(outstanding_amount)

        amount = raw.get("amount")
        if amount is not None:
            amount = to_decimal(amount)

        interest_rate = raw.get("interest_rate_percentage")
        if interest_rate is not None:
            interest_rate = to_decimal(interest_rate)
            if interest_rate is not None:
                interest_rate = interest_rate / Decimal("100")

        return ParsedAsset(
            external_id=raw.get("external_id") or "",
            status=status,
            is_eligible=raw.get("is_eligible"),
            outstanding_amount=outstanding_amount,
            amount=amount,
            proprietary_data={
                "interest_rate_percentage": interest_rate,
                "loan_status": loan_status,
            },
        )

    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]:
        """Check whether an Educa asset meets eligibility criteria.

        Rules:
        - status must be "open" (case-insensitive)
        - is_eligible must be True
        - loan_status must be "current" (case-insensitive)
        - interest_rate_percentage must not be None
        """
        reasons: list[str] = []

        if asset.status is None or asset.status.lower() != "open":
            reasons.append(f"status is '{asset.status}' (expected 'open')")

        if asset.is_eligible is not True:
            reasons.append(f"is_eligible is {asset.is_eligible} (expected True)")

        loan_status = asset.proprietary_data.get("loan_status")
        if loan_status is None or loan_status.lower() != "current":
            reasons.append(f"loan_status is '{loan_status}' (expected 'current')")

        interest_rate = asset.proprietary_data.get("interest_rate_percentage")
        if interest_rate is None:
            reasons.append("interest_rate_percentage is missing or null")

        return len(reasons) == 0, reasons

    def calculate_rate(self, assets: list[ParsedAsset]) -> Decimal:
        """Compute the weighted average loan IRR.

        All rates are in decimal (0–1) scale.
        Effective Rate = Σ(outstanding_amount_i × interest_rate_i) / Σ(outstanding_amount_i)
        """
        if not assets:
            return Decimal("0")

        numerator = Decimal("0")
        denominator = Decimal("0")

        for asset in assets:
            outstanding = to_decimal(asset.outstanding_amount)
            rate = to_decimal(asset.proprietary_data.get("interest_rate_percentage"))

            if outstanding is not None and rate is not None:
                numerator += outstanding * rate
                denominator += outstanding

        if denominator == Decimal("0"):
            return Decimal("0")

        result = numerator / denominator
        return result.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)