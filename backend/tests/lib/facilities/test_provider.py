"""Unit tests for InMemoryFacilityProvider."""

from decimal import Decimal

import pytest

from lib.facilities.internal.provider_inmemory import InMemoryFacilityProvider
from lib.facilities.internal.educa import EducaFacility


class TestGetFacility:
    """Tests for InMemoryFacilityProvider.get_facility."""

    @pytest.mark.parametrize(
        "facility_id, expected_name, expected_threshold",
        [
            ("facility-a", "Educa Capital I (ISA / Education Loans)", Decimal("0.22")),
            ("facility-b", "PayEarly US (Earned Wage Access)", Decimal("0.03")),
            ("facility-c", "Nomina Express I (Salary Advance)", Decimal("0.05")),
        ],
    )
    def test_get_facility_returns_correct_facility(
        self,
        facility_id: str,
        expected_name: str,
        expected_threshold: Decimal,
    ) -> None:
        # Arrange
        provider = InMemoryFacilityProvider()

        # Act
        result = provider.get_facility(facility_id)

        # Assert
        assert result is not None
        assert result.id == facility_id
        assert result.name == expected_name
        assert result.threshold == expected_threshold

    @pytest.mark.parametrize("facility_id", ["facility-z", ""])
    def test_get_facility_returns_none_for_unknown_id(self, facility_id: str) -> None:
        # Arrange
        provider = InMemoryFacilityProvider()

        # Act
        result = provider.get_facility(facility_id)

        # Assert
        assert result is None

    def test_get_facility_custom_facilities_dict(self) -> None:
        # Arrange
        custom = {"facility-a": EducaFacility()}
        provider = InMemoryFacilityProvider(facilities=custom)

        # Act
        result = provider.get_facility("facility-a")

        # Assert
        assert result is not None
        assert result.id == "facility-a"

    def test_get_facility_empty_dict_returns_none(self) -> None:
        # Arrange
        provider = InMemoryFacilityProvider(facilities={})

        # Act
        result = provider.get_facility("facility-a")

        # Assert
        assert result is None


class TestListFacilities:
    """Tests for InMemoryFacilityProvider.list_facilities."""

    def test_list_facilities_returns_all_with_protocol_methods(self) -> None:
        # Arrange
        provider = InMemoryFacilityProvider()

        # Act
        facilities = provider.list_facilities()

        # Assert
        assert len(facilities) == 3
        ids = {f.id for f in facilities}
        assert ids == {"facility-a", "facility-b", "facility-c"}
        for f in facilities:
            assert hasattr(f, "parse_asset")
            assert hasattr(f, "check_eligibility")
            assert hasattr(f, "calculate_rate")
            assert hasattr(f, "check_eligibility")
            assert hasattr(f, "calculate_rate")