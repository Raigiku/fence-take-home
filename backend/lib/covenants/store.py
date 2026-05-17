"""Covenant store interface.

Concrete implementations compose a CovenantRepository (for data
persistence) and a CovenantAnchor (for on-chain hash verification).
See DefaultCovenantStore for the reference implementation.
"""

from typing import Protocol

from lib.covenants.models import CovenantReport


class CovenantStore(Protocol):
    """Interface for persisting covenant reports.

    Implementations typically compose a CovenantRepository (for data
    persistence) and a CovenantAnchor (for on-chain hash verification).
    See DefaultCovenantStore for the reference implementation.
    """

    def save(self, report: CovenantReport) -> str:
        """Persist a covenant report and return its ID.

        Args:
            report: The covenant report to persist.

        Returns:
            The report's ID (already assigned by the service).
        """
        ...

    def get_report(self, report_id: str) -> CovenantReport | None:
        """Retrieve a persisted report by ID.

        Args:
            report_id: The report ID to look up.

        Returns:
            The CovenantReport if found, else None.
        """
        ...

    def list_reports(
        self, facility_id: str | None = None
    ) -> list[CovenantReport]:
        """List persisted reports, optionally filtered by facility.

        Args:
            facility_id: If provided, filter to this facility's reports.

        Returns:
            List of matching CovenantReports.
        """
        ...