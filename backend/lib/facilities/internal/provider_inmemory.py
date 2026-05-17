"""In-memory facility provider backed by the FACILITIES registry."""

from collections.abc import Mapping

from lib.facilities.facility import Facility
from lib.facilities.internal.registry import FACILITIES


class InMemoryFacilityProvider:
    """Hardcoded facility provider backed by the FACILITIES registry."""

    def __init__(self, facilities: Mapping[str, Facility] | None = None) -> None:
        self._facilities: dict[str, Facility] = dict(facilities) if facilities is not None else dict(FACILITIES)

    def get_facility(self, facility_id: str) -> Facility | None:
        return self._facilities.get(facility_id)

    def list_facilities(self) -> list[Facility]:
        return list(self._facilities.values())