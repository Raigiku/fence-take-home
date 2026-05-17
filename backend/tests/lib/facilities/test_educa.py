"""Unit tests for EducaFacility (Facility A)."""

from decimal import Decimal

import pytest

from lib.facilities.internal.educa import EducaFacility
from lib.facilities.models import ParsedAsset


@pytest.fixture()
def facility() -> EducaFacility:
    return EducaFacility()


def _make_raw(**overrides: object) -> dict:
    """Create a raw Educa asset dict with sensible defaults."""
    defaults = {
        "external_id": "EDU-STU-10001",
        "status": "open",
        "is_eligible": True,
        "loan_status": "current",
        "outstanding_amount": 4875.00,
        "interest_rate_percentage": 20.86,
        "amount": 6500.00,
    }
    defaults.update(overrides)
    return defaults


class TestEducaParseAsset:
    """Tests for EducaFacility.parse_asset()."""

    def test_extracts_normalized_fields(self, facility: EducaFacility) -> None:
        raw = _make_raw()
        result = facility.parse_asset(raw)

        assert result.external_id == "EDU-STU-10001"
        assert result.status == "open"
        assert result.is_eligible is True
        assert result.outstanding_amount == Decimal("4875")
        assert result.amount == Decimal("6500")

    def test_lowercases_status(self, facility: EducaFacility) -> None:
        raw = _make_raw(status="OPEN")
        result = facility.parse_asset(raw)

        assert result.status == "open"

    def test_puts_interest_rate_in_proprietary_data(self, facility: EducaFacility) -> None:
        raw = _make_raw()
        result = facility.parse_asset(raw)

        # Raw 20.86 is converted to decimal 0.2086
        assert result.proprietary_data["interest_rate_percentage"] == Decimal("0.2086")

    def test_puts_loan_status_in_proprietary_data_lowercased(self, facility: EducaFacility) -> None:
        raw = _make_raw(loan_status="Current")
        result = facility.parse_asset(raw)

        assert result.proprietary_data["loan_status"] == "current"

    def test_converts_outstanding_amount_from_string(self, facility: EducaFacility) -> None:
        raw = _make_raw(outstanding_amount="4875.50")
        result = facility.parse_asset(raw)

        assert result.outstanding_amount == Decimal("4875.50")

    def test_null_interest_rate_stays_null(self, facility: EducaFacility) -> None:
        raw = _make_raw(interest_rate_percentage=None)
        result = facility.parse_asset(raw)

        assert result.proprietary_data["interest_rate_percentage"] is None


class TestEducaCheckEligibility:
    """Tests for EducaFacility.check_eligibility()."""

    def test_eligible_asset_passes(self, facility: EducaFacility) -> None:
        raw = _make_raw()
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is True
        assert reasons == []

    def test_wrong_status_fails(self, facility: EducaFacility) -> None:
        raw = _make_raw(status="closed")
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("status" in r for r in reasons)

    def test_is_eligible_false_fails(self, facility: EducaFacility) -> None:
        raw = _make_raw(is_eligible=False)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("is_eligible" in r for r in reasons)

    def test_wrong_loan_status_fails(self, facility: EducaFacility) -> None:
        raw = _make_raw(loan_status="delinquent")
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("loan_status" in r for r in reasons)

    def test_null_interest_rate_fails(self, facility: EducaFacility) -> None:
        raw = _make_raw(interest_rate_percentage=None)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("interest_rate_percentage" in r for r in reasons)

    def test_case_insensitive_status(self, facility: EducaFacility) -> None:
        raw = _make_raw(status="OpEn")
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is True

    def test_multiple_failures_collects_all_reasons(self, facility: EducaFacility) -> None:
        raw = _make_raw(status="closed", is_eligible=False, loan_status="delinquent", interest_rate_percentage=None)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert len(reasons) == 4


class TestEducaCalculateRate:
    """Tests for EducaFacility.calculate_rate()."""

    def test_weighted_average_irr(self, facility: EducaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="A1",
                status="open",
                is_eligible=True,
                outstanding_amount=Decimal("4875"),
                amount=Decimal("6500"),
                proprietary_data={"interest_rate_percentage": Decimal("0.2086"), "loan_status": "current"},
            ),
            ParsedAsset(
                external_id="A2",
                status="open",
                is_eligible=True,
                outstanding_amount=Decimal("10200"),
                amount=Decimal("12000"),
                proprietary_data={"interest_rate_percentage": Decimal("0.1854"), "loan_status": "current"},
            ),
        ]
        rate = facility.calculate_rate(assets)

        # (4875*0.2086 + 10200*0.1854) / (4875 + 10200) ≈ 0.1929
        assert rate == pytest.approx(Decimal("0.19"), abs=Decimal("0.01"))

    def test_empty_assets_returns_zero(self, facility: EducaFacility) -> None:
        rate = facility.calculate_rate([])

        assert rate == Decimal("0")

    def test_skips_assets_with_null_interest_rate(self, facility: EducaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="A1",
                status="open",
                is_eligible=True,
                outstanding_amount=Decimal("1000"),
                amount=Decimal("2000"),
                proprietary_data={"interest_rate_percentage": Decimal("0.10"), "loan_status": "current"},
            ),
            ParsedAsset(
                external_id="A2",
                status="open",
                is_eligible=True,
                outstanding_amount=Decimal("1000"),
                amount=Decimal("2000"),
                proprietary_data={"interest_rate_percentage": None, "loan_status": "current"},
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Only A1 contributes: 0.10
        assert rate == pytest.approx(Decimal("0.10"))

    def test_single_asset(self, facility: EducaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="A1",
                status="open",
                is_eligible=True,
                outstanding_amount=Decimal("5000"),
                amount=Decimal("10000"),
                proprietary_data={"interest_rate_percentage": Decimal("0.15"), "loan_status": "current"},
            ),
        ]
        rate = facility.calculate_rate(assets)

        assert rate == pytest.approx(Decimal("0.15"))