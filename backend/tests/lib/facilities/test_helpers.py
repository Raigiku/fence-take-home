"""Unit tests for shared calculation helpers."""

from datetime import datetime, timezone

import pytest

from lib.facilities.helpers import months_between, parse_date, to_decimal


class TestToDecimal:
    """Tests for to_decimal()."""

    def test_converts_integer(self) -> None:
        # Arrange & Act
        result = to_decimal(42)

        # Assert
        assert result is not None
        assert result == 42

    def test_converts_float(self) -> None:
        # Arrange & Act
        result = to_decimal(3.14)

        # Assert
        assert result is not None
        assert float(result) == pytest.approx(3.14)

    def test_converts_string(self) -> None:
        # Arrange & Act
        result = to_decimal("20.86")

        # Assert
        assert result is not None
        assert float(result) == pytest.approx(20.86)

    def test_converts_decimal_string_with_many_places(self) -> None:
        # Arrange & Act
        result = to_decimal("0.00027591")

        # Assert
        assert result is not None
        assert float(result) == pytest.approx(0.00027591)

    def test_returns_none_for_none(self) -> None:
        # Arrange & Act
        result = to_decimal(None)

        # Assert
        assert result is None

    def test_returns_none_for_non_numeric_string(self) -> None:
        # Arrange & Act
        result = to_decimal("abc")

        # Assert
        assert result is None


class TestParseDate:
    """Tests for parse_date()."""

    def test_parses_iso_8601_datetime_with_timezone(self) -> None:
        # Arrange & Act
        result = parse_date("2025-06-15T09:00:00+00:00")

        # Assert
        assert result is not None
        assert result.year == 2025
        assert result.month == 6
        assert result.day == 15

    def test_parses_iso_8601_datetime_with_milliseconds(self) -> None:
        # Arrange & Act
        result = parse_date("2025-06-15T09:00:00.783+00:00")

        # Assert
        assert result is not None
        assert result.year == 2025
        assert result.month == 6
        assert result.day == 15

    def test_parses_yyyy_mm_dd(self) -> None:
        # Arrange & Act
        result = parse_date("2026-03-15")

        # Assert
        assert result is not None
        assert result.year == 2026
        assert result.month == 3
        assert result.day == 15

    def test_parses_dd_mm_yyyy(self) -> None:
        # Arrange & Act
        result = parse_date("31/01/2025")

        # Assert
        assert result is not None
        assert result.year == 2025
        assert result.month == 1
        assert result.day == 31

    def test_parses_dd_mm_yyyy_for_nomina_maturity(self) -> None:
        # Arrange & Act
        result = parse_date("28/02/2025")

        # Assert
        assert result is not None
        assert result.year == 2025
        assert result.month == 2
        assert result.day == 28

    def test_returns_none_for_none(self) -> None:
        # Arrange & Act
        result = parse_date(None)

        # Assert
        assert result is None

    def test_returns_none_for_unparseable_string(self) -> None:
        # Arrange & Act
        result = parse_date("not-a-date")

        # Assert
        assert result is None

    def test_returns_none_for_non_string_non_datetime(self) -> None:
        # Arrange & Act
        result = parse_date(12345)

        # Assert
        assert result is None

    def test_passes_through_datetime_with_timezone(self) -> None:
        # Arrange
        dt = datetime(2025, 6, 15, 9, 0, tzinfo=timezone.utc)

        # Act
        result = parse_date(dt)

        # Assert
        assert result == dt

    def test_adds_utc_to_naive_datetime(self) -> None:
        # Arrange
        dt = datetime(2025, 6, 15, 9, 0)

        # Act
        result = parse_date(dt)

        # Assert
        assert result is not None
        assert result.tzinfo == timezone.utc


class TestMonthsBetween:
    """Tests for months_between()."""

    def test_same_month_returns_minimum_one(self) -> None:
        # Arrange
        start = datetime(2024, 5, 31, tzinfo=timezone.utc)
        end = datetime(2024, 5, 31, tzinfo=timezone.utc)

        # Act
        result = months_between(start, end)

        # Assert
        assert result == 1

    def test_eight_months(self) -> None:
        # Arrange — origination 2024-05-31, maturity 2025-01-31
        start = datetime(2024, 5, 31, tzinfo=timezone.utc)
        end = datetime(2025, 1, 31, tzinfo=timezone.utc)

        # Act
        result = months_between(start, end)

        # Assert
        assert result == 8

    def test_twelve_months(self) -> None:
        # Arrange — origination 2024-06-01, maturity 2025-06-01
        start = datetime(2024, 6, 1, tzinfo=timezone.utc)
        end = datetime(2025, 6, 1, tzinfo=timezone.utc)

        # Act
        result = months_between(start, end)

        # Assert
        assert result == 12

    def test_nine_months(self) -> None:
        # Arrange — origination 2024-06-09, maturity 2025-02-28
        start = datetime(2024, 6, 9, tzinfo=timezone.utc)
        end = datetime(2025, 2, 28, tzinfo=timezone.utc)

        # Act
        result = months_between(start, end)

        # Assert
        assert result == 8

    def test_returns_minimum_one_for_negative_months(self) -> None:
        # Arrange — end before start
        start = datetime(2025, 6, 1, tzinfo=timezone.utc)
        end = datetime(2025, 1, 1, tzinfo=timezone.utc)

        # Act
        result = months_between(start, end)

        # Assert
        assert result == 1