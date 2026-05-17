"""Default covenant store — composes a repository and an anchor.

Persists the full report to a CovenantRepository (in-memory, etc.)
and publishes its effective rate and hash on-chain via a CovenantAnchor
(smart contract, no-op). If anchoring fails, the report is still saved
to the repository — the anchor_receipt field will be None, indicating
the report is not yet anchored.
"""

from __future__ import annotations

from dataclasses import replace

from lib.covenants.anchor import CovenantAnchor
from lib.covenants.models import CovenantReport
from lib.covenants.repository import CovenantRepository
from lib.errors import AnchorError


class DefaultCovenantStore:
    """Composes a CovenantRepository and a CovenantAnchor.

    - save(): publishes the report's rate and hash on-chain, then persists the full
      report to the repository. If publishing fails, the report is still
      saved (without an anchor_receipt).
    - get_report() / list_reports(): delegate to the repository only.
    """

    def __init__(
        self,
        repository: CovenantRepository,
        anchor: CovenantAnchor,
    ) -> None:
        """Initialize with a repository and an anchor.

        Args:
            repository: The data sink for persisting full reports.
            anchor: The on-chain anchor for hash verification.
        """
        self._repository = repository
        self._anchor = anchor

    def save(self, report: CovenantReport) -> str:
        """Persist the report and publish its rate and hash on-chain.

        Publishing is attempted first. If it fails (e.g., Anvil not running),
        the report is still saved to the repository without an anchor_receipt.
        The missing anchor_receipt indicates the report is not yet anchored.

        Args:
            report: The covenant report to persist.

        Returns:
            The report's ID.
        """
        # 1. Persist to repository first
        report_id = self._repository.save(report)

        # 2. Anchor on-chain; if it fails, the report is still saved
        #    without an anchor_receipt, indicating it is not yet anchored.
        try:
            receipt = self._anchor.anchor(report)
            anchored_report = replace(report, anchor_receipt=receipt)
            self._repository.save(anchored_report)
        except AnchorError:
            pass

        return report_id

    def get_report(self, report_id: str) -> CovenantReport | None:
        """Retrieve a persisted report by ID.

        Args:
            report_id: The report ID to look up.

        Returns:
            The CovenantReport if found, else None.
        """
        return self._repository.get_report(report_id)

    def list_reports(
        self, facility_id: str | None = None
    ) -> list[CovenantReport]:
        """List persisted reports, optionally filtered by facility.

        Args:
            facility_id: If provided, filter to this facility's reports.

        Returns:
            List of matching CovenantReports.
        """
        return self._repository.list_reports(facility_id=facility_id)