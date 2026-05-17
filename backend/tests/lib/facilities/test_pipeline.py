"""Unit tests for parse_and_filter_assets pipeline function."""

from decimal import Decimal
from typing import Any

from lib.facilities.models import ExcludedAsset, ParsedAsset
from lib.facilities.pipeline import parse_and_filter_assets


class FakeFacility:
    """Hand-rolled fake Facility for testing the pipeline in isolation."""

    def __init__(
        self,
        parse_fn: Any = None,
        eligibility_fn: Any = None,
    ) -> None:
        self._parse_fn = parse_fn or self._default_parse
        self._eligibility_fn = eligibility_fn or self._default_eligibility

    id: str = "fake-facility"
    name: str = "Fake Facility"
    threshold: Decimal = Decimal("10.0")
    breach_consequence: str = "Fake breach consequence"

    def calculate_rate(self, assets: list[ParsedAsset]) -> Decimal:
        return Decimal("0")

    def parse_asset(self, raw: dict[str, Any]) -> ParsedAsset:
        return self._parse_fn(raw)

    def check_eligibility(self, asset: ParsedAsset) -> tuple[bool, list[str]]:
        return self._eligibility_fn(asset)

    @staticmethod
    def _default_parse(raw: dict[str, Any]) -> ParsedAsset:
        return ParsedAsset(
            external_id=raw.get("external_id", ""),
            status=raw.get("status"),
            is_eligible=raw.get("is_eligible"),
            outstanding_amount=raw.get("outstanding_amount"),
            amount=raw.get("amount"),
            proprietary_data=raw.get("proprietary_data", {}),
        )

    @staticmethod
    def _default_eligibility(asset: ParsedAsset) -> tuple[bool, list[str]]:
        if asset.is_eligible:
            return True, []
        return False, ["not eligible"]


def _make_raw(**overrides: object) -> dict:
    defaults: dict[str, Any] = {
        "external_id": "ASSET-001",
        "status": "active",
        "is_eligible": True,
        "outstanding_amount": 1000.0,
        "amount": 2000.0,
        "proprietary_data": {},
    }
    defaults.update(overrides)
    return defaults


class TestParseAndFilterAssets:
    """Tests for parse_and_filter_assets()."""

    def test_all_eligible_returns_all_included(self) -> None:
        # Arrange
        facility = FakeFacility()
        raw_assets = [_make_raw(external_id="A1"), _make_raw(external_id="A2")]

        # Act
        included, excluded = parse_and_filter_assets(raw_assets, facility)

        # Assert
        assert len(included) == 2
        assert len(excluded) == 0
        assert included[0].external_id == "A1"
        assert included[1].external_id == "A2"

    def test_all_ineligible_returns_all_excluded(self) -> None:
        # Arrange
        facility = FakeFacility()
        raw_assets = [
            _make_raw(external_id="B1", is_eligible=False),
            _make_raw(external_id="B2", is_eligible=False),
        ]

        # Act
        included, excluded = parse_and_filter_assets(raw_assets, facility)

        # Assert
        assert len(included) == 0
        assert len(excluded) == 2
        assert excluded[0].external_id == "B1"
        assert excluded[1].external_id == "B2"
        assert excluded[0].reasons == ["not eligible"]

    def test_mixed_eligibility_splits_correctly(self) -> None:
        # Arrange
        facility = FakeFacility()
        raw_assets = [
            _make_raw(external_id="C1", is_eligible=True),
            _make_raw(external_id="C2", is_eligible=False),
            _make_raw(external_id="C3", is_eligible=True),
        ]

        # Act
        included, excluded = parse_and_filter_assets(raw_assets, facility)

        # Assert
        assert len(included) == 2
        assert len(excluded) == 1
        assert included[0].external_id == "C1"
        assert included[1].external_id == "C3"
        assert excluded[0].external_id == "C2"

    def test_empty_input_returns_empty_lists(self) -> None:
        # Arrange
        facility = FakeFacility()

        # Act
        included, excluded = parse_and_filter_assets([], facility)

        # Assert
        assert included == []
        assert excluded == []

    def test_excluded_asset_carries_reasons_from_facility(self) -> None:
        # Arrange
        def eligibility_with_reasons(asset: ParsedAsset) -> tuple[bool, list[str]]:
            if asset.is_eligible:
                return True, []
            return False, [f"status={asset.status}", "is_eligible=False"]

        facility = FakeFacility(eligibility_fn=eligibility_with_reasons)
        raw_assets = [_make_raw(external_id="D1", is_eligible=False, status="closed")]

        # Act
        included, excluded = parse_and_filter_assets(raw_assets, facility)

        # Assert
        assert len(included) == 0
        assert len(excluded) == 1
        assert excluded[0].external_id == "D1"
        assert excluded[0].reasons == ["status=closed", "is_eligible=False"]

    def test_delegates_parse_to_facility(self) -> None:
        # Arrange
        call_log: list[dict[str, Any]] = []

        def tracking_parse(raw: dict[str, Any]) -> ParsedAsset:
            call_log.append(raw)
            return ParsedAsset(
                external_id=raw["external_id"],
                status=raw.get("status"),
                is_eligible=raw.get("is_eligible"),
                outstanding_amount=raw.get("outstanding_amount"),
                amount=raw.get("amount"),
            )

        facility = FakeFacility(parse_fn=tracking_parse)
        raw_assets = [_make_raw(external_id="E1")]

        # Act
        parse_and_filter_assets(raw_assets, facility)

        # Assert
        assert len(call_log) == 1
        assert call_log[0]["external_id"] == "E1"