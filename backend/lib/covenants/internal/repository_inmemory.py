"""In-memory covenant repository.

Stores persisted reports in a dict keyed by report ID. Data is lost on
process restart — use a persistent repository for production.
"""

from __future__ import annotations

from lib.covenants.models import CovenantReport


class InMemoryCovenantRepository:
    """Persists covenant reports to an in-memory dict.

    For testing and simple deployments. Use a persistent repository for production.
    """

    def __init__(self) -> None:
        self._reports: dict[str, CovenantReport] = {}

    def save(self, report: CovenantReport) -> str:
        """Persist the report and return its ID.

        Args:
            report: The covenant report to persist.

        Returns:
            The report's ID (already assigned by the service).
        """
        self._reports[report.id] = report
        return report.id

    def get_report(self, report_id: str) -> CovenantReport | None:
        """Retrieve a persisted report by ID.

        Args:
            report_id: The report ID to look up.

        Returns:
            The CovenantReport if found, else None.
        """
        return self._reports.get(report_id)

    def list_reports(
        self, facility_id: str | None = None
    ) -> list[CovenantReport]:
        """List persisted reports, optionally filtered by facility.

        Args:
            facility_id: If provided, filter to this facility's reports.

        Returns:
            List of matching CovenantReports.
        """
        reports = list(self._reports.values())
        if facility_id is not None:
            reports = [r for r in reports if r.facility_id == facility_id]
        return reports