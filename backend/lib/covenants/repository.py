"""Covenant repository interface.

Concrete implementations (in-memory, etc.) persist the full covenant
report data for querying, dashboards, and API reads.
"""

from typing import Protocol

from lib.covenants.models import CovenantReport


class CovenantRepository(Protocol):
    """Interface for persisting and retrieving covenant reports.

    Implementations store the full report data and support queries
    by ID or facility. This is the primary data sink for business logic.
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