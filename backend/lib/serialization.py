"""JSON serialization utilities for Decimal values.

Provides a custom JSON encoder that serializes Decimal values as strings
for full precision round-tripping, and a decoder hook that converts
numeric strings back to Decimal for known monetary/rate fields.
"""

from decimal import Decimal
from json import JSONEncoder
from typing import Any


class DecimalEncoder(JSONEncoder):
    """JSON encoder that serializes Decimal values as strings.

    Decimal values are serialized as their string representation (e.g.,
    Decimal("0.1929") becomes "0.1929") to preserve full precision.
    This avoids the precision loss that occurs when converting Decimal
    to float for JSON serialization.
    """

    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return str(o)
        return super().default(o)