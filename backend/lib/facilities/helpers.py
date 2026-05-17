"""Shared calculation helpers used by facility implementations."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


def to_decimal(value: Any) -> Decimal | None:  # noqa: ANN401
    """Convert a value to Decimal, returning None if conversion fails."""
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def parse_date(value: Any) -> datetime | None:  # noqa: ANN401
    """Parse a date value from various formats.

    Supports:
        - ISO 8601 (e.g. '2025-06-15T09:00:00+00:00')
        - YYYY-MM-DD (e.g. '2025-06-15')
        - DD/MM/YYYY (e.g. '31/01/2025')

    All returned datetimes are offset-aware (UTC) to avoid
    mixing naive and aware datetimes in calculations.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    if not isinstance(value, str):
        return None

    # Try ISO 8601 first (covers YYYY-MM-DD and full datetime)
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(value, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue

    # Try DD/MM/YYYY
    try:
        dt = datetime.strptime(value, "%d/%m/%Y")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass

    return None


def months_between(start: datetime, end: datetime) -> int:
    """Calculate the number of months between two dates.

    Returns at least 1 month (minimum tenor for annualization).
    """
    months = (end.year - start.year) * 12 + (end.month - start.month)
    return max(months, 1)