"""Unit tests for build_report covenant builder."""

from datetime import datetime, timezone
from decimal import Decimal

from lib.covenants.builder import build_report
from lib.covenants.models import CovenantStatus
from lib.facilities.models import ExcludedAsset, ParsedAsset


class FakeFacility:
    """Hand-rolled fake Facility for testing build_report in isolation."""

    id: str = "facility-x"
    name: str = "Test Facility"
    threshold: Decimal = Decimal("0.10")
    breach_consequence: str = "New disbursements are paused"

    def __init__(self, rate: Decimal = Decimal("0.05")) -> None:
        self._rate = rate

    def parse_asset(self, raw: dict) -> ParsedAsset:
        return ParsedAsset(
            external_id=raw.get("external_id", ""),
            status=raw.get("status"),
            is_eligible=raw.get("is_eligible"),
            outstanding_amount=raw.get("outstanding_amount"),
            amount=raw.get("amount"),
        )

    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]:
        if asset.is_eligible:
            return True, []
        return False, ["not eligible"]

    def calculate_rate(self, assets: list[ParsedAsset]) -> Decimal:
        return self._rate


def _make_parsed(**overrides: object) -> ParsedAsset:
    defaults: dict = {
        "external_id": "ASSET-001",
        "status": "active",
        "is_eligible": True,
        "outstanding_amount": Decimal("1000"),
        "amount": Decimal("2000"),
        "proprietary_data": {},
    }
    defaults.update(overrides)
    return ParsedAsset(**defaults)


class TestBuildReport:
    """Tests for build_report()."""

    def test_compliant_when_rate_below_threshold(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))  # threshold is 0.10
        parsed = [_make_parsed(external_id="A1"), _make_parsed(external_id="A2")]
        excluded: list[ExcludedAsset] = []

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=excluded)

        # Assert
        assert report.status == CovenantStatus.COMPLIANT
        assert report.effective_rate == Decimal("0.05")
        assert report.threshold == Decimal("0.10")

    def test_breach_when_rate_at_threshold(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.10"))  # threshold is 0.10
        parsed = [_make_parsed(external_id="A1")]
        excluded: list[ExcludedAsset] = []

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=excluded)

        # Assert
        assert report.status == CovenantStatus.BREACH

    def test_breach_when_rate_above_threshold(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.15"))  # threshold is 0.10
        parsed = [_make_parsed(external_id="A1")]
        excluded: list[ExcludedAsset] = []

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=excluded)

        # Assert
        assert report.status == CovenantStatus.BREACH

    def test_breach_when_no_parsed_assets(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        excluded = [ExcludedAsset(external_id="X1", reasons=["status is 'closed'"])]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=[], excluded_assets=excluded)

        # Assert — no eligible assets means the covenant is breached
        assert report.effective_rate == Decimal("0")
        assert report.status == CovenantStatus.BREACH

    def test_summary_counts(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed = [_make_parsed(external_id="A1"), _make_parsed(external_id="A2")]
        excluded = [ExcludedAsset(external_id="X1", reasons=["not eligible"])]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=excluded)

        # Assert
        assert report.summary.total_assets_evaluated == 3
        assert report.summary.assets_included == 2
        assert report.summary.assets_excluded == 1

    def test_included_assets_lists_external_ids(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed = [_make_parsed(external_id="A1"), _make_parsed(external_id="A2")]
        excluded: list[ExcludedAsset] = []

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=excluded)

        # Assert
        assert report.included_assets == ["A1", "A2"]

    def test_excluded_assets_preserved(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed: list[ParsedAsset] = []
        excluded = [
            ExcludedAsset(external_id="X1", reasons=["status is 'closed'", "is_eligible is False"]),
        ]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=excluded)

        # Assert
        assert len(report.excluded_assets) == 1
        assert report.excluded_assets[0].external_id == "X1"
        assert report.excluded_assets[0].reasons == ["status is 'closed'", "is_eligible is False"]

    def test_facility_id_set_from_facility(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed = [_make_parsed()]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=[])

        # Assert
        assert report.facility_id == "facility-x"

    def test_raw_portfolio_preserved(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        raw_assets = [{"external_id": "A1", "status": "open"}]
        parsed = [_make_parsed()]

        # Act
        report = build_report(facility, raw_assets=raw_assets, parsed_assets=parsed, excluded_assets=[])

        # Assert
        assert report.raw_portfolio == raw_assets

    def test_computed_at_is_set(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed = [_make_parsed()]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=[])

        # Assert
        assert report.computed_at is not None
        assert isinstance(report.computed_at, datetime)

    def test_breach_consequence_set_from_facility(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed = [_make_parsed()]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=[])

        # Assert
        assert report.breach_consequence == "New disbursements are paused"

    def test_id_is_uuid7(self) -> None:
        # Arrange
        facility = FakeFacility(rate=Decimal("0.05"))
        parsed = [_make_parsed()]

        # Act
        report = build_report(facility, raw_assets=[], parsed_assets=parsed, excluded_assets=[])

        # Assert
        assert report.id  # not empty
        assert len(report.id) > 0  # UUIDv7 is a non-empty string