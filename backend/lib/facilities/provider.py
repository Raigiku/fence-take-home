"""Facility provider interface."""

from typing import Protocol

from lib.facilities.facility import Facility


class FacilityProvider(Protocol):
    """Interface for fetching facility implementations."""

    def get_facility(self, facility_id: str) -> Facility | None:
        """Return the facility for the given ID, or None if not found."""
        ...

    def list_facilities(self) -> list[Facility]:
        """Return all available facility implementations."""
        ...
