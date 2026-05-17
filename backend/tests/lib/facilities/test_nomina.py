"""Unit tests for NominaFacility (Facility C)."""

from decimal import Decimal

import pytest

from lib.facilities.internal.nomina import NominaFacility
from lib.facilities.models import ParsedAsset


@pytest.fixture()
def facility() -> NominaFacility:
    return NominaFacility()


def _make_raw(**overrides: object) -> dict:
    """Create a raw Nomina asset dict with sensible defaults."""
    defaults = {
        "external_id": "NOMINA-202406-38893",
        "status": "active",
        "is_eligible": True,
        "outstanding_amount": 900.00,
        "amount": 1800.00,
        "fee_percentage": 2.5,
        "origination_date": "2024-05-31",
        "maturity_date": "31/01/2025",
    }
    defaults.update(overrides)
    return defaults


class TestNominaParseAsset:
    """Tests for NominaFacility.parse_asset()."""

    def test_extracts_normalized_fields(self, facility: NominaFacility) -> None:
        raw = _make_raw()
        result = facility.parse_asset(raw)

        assert result.external_id == "NOMINA-202406-38893"
        assert result.status == "active"
        assert result.is_eligible is True
        assert result.outstanding_amount == Decimal("900")
        assert result.amount == Decimal("1800")

    def test_lowercases_status(self, facility: NominaFacility) -> None:
        raw = _make_raw(status="ACTIVE")
        result = facility.parse_asset(raw)

        assert result.status == "active"

    def test_puts_proprietary_fields_in_data(self, facility: NominaFacility) -> None:
        raw = _make_raw()
        result = facility.parse_asset(raw)

        # Raw 2.5 is converted to decimal 0.025
        assert result.proprietary_data["fee_percentage"] == Decimal("0.025")
        assert result.proprietary_data["origination_date"] == "2024-05-31"
        assert result.proprietary_data["maturity_date"] == "31/01/2025"


class TestNominaCheckEligibility:
    """Tests for NominaFacility.check_eligibility()."""

    def test_eligible_asset_passes(self, facility: NominaFacility) -> None:
        raw = _make_raw()
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is True
        assert reasons == []

    def test_wrong_status_fails(self, facility: NominaFacility) -> None:
        raw = _make_raw(status="inactive")
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("status" in r for r in reasons)

    def test_is_eligible_false_fails(self, facility: NominaFacility) -> None:
        raw = _make_raw(is_eligible=False)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("is_eligible" in r for r in reasons)

    def test_zero_outstanding_fails(self, facility: NominaFacility) -> None:
        raw = _make_raw(outstanding_amount=0)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("outstanding_amount" in r and "> 0" in r for r in reasons)

    def test_null_outstanding_fails(self, facility: NominaFacility) -> None:
        raw = _make_raw(outstanding_amount=None)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert any("outstanding_amount" in r and "missing" in r for r in reasons)

    def test_multiple_failures_collects_all_reasons(self, facility: NominaFacility) -> None:
        raw = _make_raw(status="inactive", is_eligible=False, outstanding_amount=0)
        asset = facility.parse_asset(raw)
        is_eligible, reasons = facility.check_eligibility(asset)

        assert is_eligible is False
        assert len(reasons) == 3


class TestNominaCalculateRate:
    """Tests for NominaFacility.calculate_rate()."""

    def test_weighted_annualized_fee(self, facility: NominaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="C1",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("900"),
                amount=Decimal("1800"),
                proprietary_data={
                    "fee_percentage": Decimal("0.025"),
                    "origination_date": "2024-05-31",
                    "maturity_date": "31/01/2025",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # 8 months tenor, annualized_fee = 0.025 * (12/8) = 0.0375
        # weighted = 900 * 0.0375 / 900 = 0.0375
        assert rate == pytest.approx(Decimal("0.04"), abs=Decimal("0.005"))

    def test_empty_assets_returns_zero(self, facility: NominaFacility) -> None:
        rate = facility.calculate_rate([])

        assert rate == Decimal("0")

    def test_skips_assets_with_null_fee_percentage(self, facility: NominaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="C1",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("900"),
                amount=Decimal("1800"),
                proprietary_data={
                    "fee_percentage": None,
                    "origination_date": "2024-05-31",
                    "maturity_date": "31/01/2025",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Asset with null fee_percentage is skipped, denominator is 0
        assert rate == Decimal("0")

    def test_multiple_assets_weighted(self, facility: NominaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="C1",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("900"),
                amount=Decimal("1800"),
                proprietary_data={
                    "fee_percentage": Decimal("0.025"),
                    "origination_date": "2024-05-31",
                    "maturity_date": "31/01/2025",
                },
            ),
            ParsedAsset(
                external_id="C2",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("1100"),
                amount=Decimal("2200"),
                proprietary_data={
                    "fee_percentage": Decimal("0.03"),
                    "origination_date": "2024-06-01",
                    "maturity_date": "2025-06-01",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # C1: 8 months tenor, annualized_fee = 0.025 * (12/8) = 0.0375
        # C2: 12 months tenor, annualized_fee = 0.03 * (12/12) = 0.03
        # weighted = (900*0.0375 + 1100*0.03) / (900 + 1100) = (33.75 + 33) / 2000 = 0.033375
        assert rate == pytest.approx(Decimal("0.03"), abs=Decimal("0.005"))

    def test_skips_assets_with_null_origination_date(self, facility: NominaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="C1",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("900"),
                amount=Decimal("1800"),
                proprietary_data={
                    "fee_percentage": Decimal("0.025"),
                    "origination_date": None,
                    "maturity_date": "31/01/2025",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Asset with null origination_date is skipped
        assert rate == Decimal("0")

    def test_skips_assets_with_null_maturity_date(self, facility: NominaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="C1",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("900"),
                amount=Decimal("1800"),
                proprietary_data={
                    "fee_percentage": Decimal("0.025"),
                    "origination_date": "2024-05-31",
                    "maturity_date": None,
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Asset with null maturity_date is skipped
        assert rate == Decimal("0")

    def test_same_month_tenor_uses_minimum_one(self, facility: NominaFacility) -> None:
        assets = [
            ParsedAsset(
                external_id="C1",
                status="active",
                is_eligible=True,
                outstanding_amount=Decimal("1000"),
                amount=Decimal("2000"),
                proprietary_data={
                    "fee_percentage": Decimal("0.02"),
                    # Same month → months_between returns 1
                    "origination_date": "2024-06-01",
                    "maturity_date": "2024-06-30",
                },
            ),
        ]
        rate = facility.calculate_rate(assets)

        # Same month → months_between returns 1
        # annualized_fee = 0.02 * (12/1) = 0.24
        assert rate == pytest.approx(Decimal("0.24"))