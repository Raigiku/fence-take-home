"""Unit tests for PayEarlyFacility (Facility B)."""

from decimal import Decimal

import pytest

from lib.facilities.internal.payearly import PayEarlyFacility
from lib.facilities.models import ParsedAsset


@pytest.fixture()
def facility() -> PayEarlyFacility:
    return PayEarlyFacility()


def _make_raw(**overrides: object) -> dict:
    """Create a raw PayEarly asset dict with sensible defaults."""
    defaults = {
        "external_id": "b60d823e-618e-4f08-9c98-cf65264151f0",
        "status": "PERFORMING",
        "is_eligible": True,
        "outstanding_principal_amount": 3400.00,
        "total_principal_amount": 8500.00,
        "total_fee_amount": 1.75,
        "created_at": "2025-06-15T09:00:00+00:00",
        "due_date": "2026-03-15",
        "amount": 8500.00,
    }
    defaults.update(overrides)
    return defaults


class TestPayEarlyParseAsset:
    """Tests for PayEarlyFacility.parse_asset()."""

    def test_maps_outstanding_principal_to_outstanding_amount(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw()
        result = facility.parse_asset(raw)

        assert result.outstanding_amount == Decimal("3400")

    def test_lowercases_status(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw(status="PERFORMING")
        result = facility.parse_asset(raw)

        assert result.status == "performing"

    def test_puts_proprietary_fields_in_data(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw()
        result = facility.parse_asset(raw)

        assert result.proprietary_data["outstanding_principal_amount"] == Decimal("3400")
        assert result.proprietary_data["total_principal_amount"] == Decimal("8500")
        assert result.proprietary_data["total_fee_amount"] == Decimal("1.75")
        assert result.proprietary_data["created_at"] == "2025-06-15T09:00:00+00:00"
        assert result.proprietary_data["due_date"] == "2026-03-15"


class TestPayEarlyCheckEligibility:
    """Tests for PayEarlyFacility.check_eligibility()."""

    def test_eligible_asset_passes(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw()
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is True
        assert reasons == []

    def test_wrong_status_fails(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw(status="defaulted")
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("status" in r for r in reasons)

    def test_is_eligible_false_fails(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw(is_eligible=False)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("is_eligible" in r for r in reasons)

    def test_zero_outstanding_fails(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw(outstanding_principal_amount=0)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("outstanding_amount" in r and "> 0" in r for r in reasons)

    def test_null_outstanding_fails(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw(outstanding_principal_amount=None)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("outstanding_amount" in r and "missing" in r for r in reasons)

    def test_multiple_failures_collects_all_reasons(self, facility: PayEarlyFacility) -> None:
        raw = _make_raw(status="defaulted", is_eligible=False, outstanding_principal_amount=0)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert len(reasons) == 3


class TestPayEarlyCalculateRate:
    """Tests for PayEarlyFacility.calculate_rate()."""

    def test_portfolio_fee_yield(self, facility: PayEarlyFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="B1",
                status="performing",
                is_eligible=True,
                outstanding_amount=Decimal("3400"),
                amount=Decimal("8500"),
                proprietary_data={
                    "outstanding_principal_amount": Decimal("3400"),
                    "total_principal_amount": Decimal("8500"),
                    "total_fee_amount": Decimal("1.75"),
                    "created_at": "2025-06-15T09:00:00+00:00",
                    "due_date": "2026-03-15",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Step-by-step calculation:
        # tenor_days = (2026-03-15 - 2025-06-15).days = 273
        # fee_yield = (1.75 / 8500) * (365 / 273) = 0.000275258...
        # weighted = 3400 * 0.000275258 / 3400 = 0.000275258...
        # Rounded to 4 decimal places: 0.0003
        assert rate == pytest.approx(Decimal("0.0002753"), abs=Decimal("0.0001"))

    def test_empty_assets_returns_zero(self, facility: PayEarlyFacility) -> None:
        rate = facility.calculate_rate([])

        assert rate == Decimal("0")

    def test_skips_assets_with_null_fee_amount(self, facility: PayEarlyFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="B1",
                status="performing",
                is_eligible=True,
                outstanding_amount=Decimal("3400"),
                amount=Decimal("8500"),
                proprietary_data={
                    "outstanding_principal_amount": Decimal("3400"),
                    "total_principal_amount": Decimal("8500"),
                    "total_fee_amount": None,
                    "created_at": "2025-06-15T09:00:00+00:00",
                    "due_date": "2026-03-15",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Asset with null total_fee_amount is skipped, denominator is 0
        assert rate == Decimal("0")

    def test_skips_assets_with_null_dates(self, facility: PayEarlyFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="B1",
                status="performing",
                is_eligible=True,
                outstanding_amount=Decimal("3400"),
                amount=Decimal("8500"),
                proprietary_data={
                    "outstanding_principal_amount": Decimal("3400"),
                    "total_principal_amount": Decimal("8500"),
                    "total_fee_amount": Decimal("1.75"),
                    "created_at": None,
                    "due_date": "2026-03-15",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Asset with null created_at is skipped
        assert rate == Decimal("0")

    def test_skips_assets_with_zero_tenor_days(self, facility: PayEarlyFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="B1",
                status="performing",
                is_eligible=True,
                outstanding_amount=Decimal("3400"),
                amount=Decimal("8500"),
                proprietary_data={
                    "outstanding_principal_amount": Decimal("3400"),
                    "total_principal_amount": Decimal("8500"),
                    "total_fee_amount": Decimal("1.75"),
                    # Same date → zero tenor days
                    "created_at": "2025-06-15",
                    "due_date": "2025-06-15",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Asset with zero tenor days is skipped
        assert rate == Decimal("0")

    def test_multiple_assets_weighted(self, facility: PayEarlyFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="B1",
                status="performing",
                is_eligible=True,
                outstanding_amount=Decimal("3400"),
                amount=Decimal("8500"),
                proprietary_data={
                    "outstanding_principal_amount": Decimal("3400"),
                    "total_principal_amount": Decimal("8500"),
                    "total_fee_amount": Decimal("1.75"),
                    "created_at": "2025-06-15T09:00:00+00:00",
                    "due_date": "2026-03-15",
                },
            ),
            ParsedAsset(
                external_id="B2",
                status="performing",
                is_eligible=True,
                outstanding_amount=Decimal("15610.35"),
                amount=Decimal("22300.50"),
                proprietary_data={
                    "outstanding_principal_amount": Decimal("15610.35"),
                    "total_principal_amount": Decimal("22300.50"),
                    "total_fee_amount": Decimal("4.60"),
                    "created_at": "2025-08-01T14:30:00+00:00",
                    "due_date": "2026-06-01",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Both assets contribute to the weighted average (percentage scale)
        assert rate > Decimal("0")
        assert isinstance(rate, Decimal)