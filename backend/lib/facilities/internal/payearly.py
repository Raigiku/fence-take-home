"""PayEarly US (Earned Wage Access) — Facility B implementation."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from lib.facilities.helpers import parse_date, to_decimal
from lib.facilities.models import ParsedAsset


class PayEarlyFacility:
    """Facility B — PayEarly US (Earned Wage Access).

    Parses EWA advance assets, checks eligibility, and computes
    the portfolio fee yield.
    """

    id: str = "facility-b"
    name: str = "PayEarly US (Earned Wage Access)"
    threshold: Decimal = Decimal("0.03")
    breach_consequence: str = "Triggers an Advance Cap Review"

    def parse_asset(self, raw: dict[str, Any]) -> ParsedAsset:
        """Parse a raw PayEarly asset into a ParsedAsset.

        Maps outstanding_principal_amount → outstanding_amount (canonical).
        Puts outstanding_principal_amount, total_principal_amount,
        total_fee_amount, created_at, due_date into proprietary_data.
        """
        status = raw.get("status")
        if isinstance(status, str):
            status = status.lower()

        # Facility B uses outstanding_principal_amount as the originator field
        outstanding_amount = raw.get("outstanding_principal_amount")
        if outstanding_amount is not None:
            outstanding_amount = to_decimal(outstanding_amount)

        amount = raw.get("amount")
        if amount is not None:
            amount = to_decimal(amount)

        return ParsedAsset(
            external_id=raw.get("external_id") or "",
            status=status,
            is_eligible=raw.get("is_eligible"),
            outstanding_amount=outstanding_amount,
            amount=amount,
            proprietary_data={
                "outstanding_principal_amount": to_decimal(raw.get("outstanding_principal_amount")),
                "total_principal_amount": to_decimal(raw.get("total_principal_amount")),
                "total_fee_amount": to_decimal(raw.get("total_fee_amount")),
                "created_at": raw.get("created_at"),
                "due_date": raw.get("due_date"),
            },
        )

    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]:
        """Check whether a PayEarly asset meets eligibility criteria.

        Rules:
        - status must be "performing" (case-insensitive)
        - is_eligible must be True
        - outstanding_amount must not be None and must be > 0
        """
        reasons: list[str] = []

        if asset.status is None or asset.status.lower() != "performing":
            reasons.append(f"status is '{asset.status}' (expected 'performing')")

        if asset.is_eligible is not True:
            reasons.append(f"is_eligible is {asset.is_eligible} (expected True)")

        if asset.outstanding_amount is None:
            reasons.append("outstanding_amount is missing or null")
        elif asset.outstanding_amount <= 0:
            reasons.append(f"outstanding_amount is {asset.outstanding_amount} (must be > 0)")

        return len(reasons) == 0, reasons

    def calculate_rate(self, assets: list[ParsedAsset]) -> Decimal:
        """Compute the portfolio fee yield.

        All rates are in decimal (0–1) scale.
        For each eligible asset:
            fee_yield_i = (total_fee_amount_i / total_principal_amount_i) × (365 / tenor_days_i)
            tenor_days_i = (due_date - created_at).days

        Effective Rate = Σ(outstanding_principal_amount_i × fee_yield_i) / Σ(outstanding_principal_amount_i)
        """
        if not assets:
            return Decimal("0")

        numerator = Decimal("0")
        denominator = Decimal("0")

        for asset in assets:
            outstanding = to_decimal(asset.outstanding_amount)
            total_fee = to_decimal(asset.proprietary_data.get("total_fee_amount"))
            total_principal = to_decimal(asset.proprietary_data.get("total_principal_amount"))
            created_at = parse_date(asset.proprietary_data.get("created_at"))
            due_date = parse_date(asset.proprietary_data.get("due_date"))

            if outstanding is None or total_fee is None or total_principal is None:
                continue
            if created_at is None or due_date is None:
                continue
            if total_principal == Decimal("0"):
                continue

            tenor_days = Decimal((due_date - created_at).days)
            if tenor_days == Decimal("0"):
                continue

            fee_yield = (total_fee / total_principal) * (Decimal("365") / tenor_days)
            numerator += outstanding * fee_yield
            denominator += outstanding

        if denominator == Decimal("0"):
            return Decimal("0")

        result = numerator / denominator
        return result.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)