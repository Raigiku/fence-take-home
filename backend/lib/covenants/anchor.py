"""Covenant anchor interface.

Concrete implementations (smart contract, no-op) publish a covenant
report's effective rate and hash on an immutable ledger for trustless
verification.
"""

from typing import Protocol

from lib.covenants.models import AnchorReceipt, CovenantReport, OnChainCovenant


class CovenantAnchor(Protocol):
    """Interface for publishing covenant reports on-chain.

    Implementations take a report and publish its effective rate and
    hash to an immutable ledger. The rate is directly readable on-chain,
    and the hash enables tamper-proof verification of the full report data.
    """

    def anchor(self, report: CovenantReport) -> AnchorReceipt:
        """Publish a report's rate and hash on-chain and return a receipt.

        Args:
            report: The covenant report to publish.

        Returns:
            An AnchorReceipt with the on-chain transaction details.

        Raises:
            AnchorError: If the on-chain transaction fails.
        """
        ...

    def get_covenant(self, facility_id: str) -> OnChainCovenant | None:
        """Read the on-chain covenant data for a facility.

        Args:
            facility_id: The facility identifier (e.g. "facility-a").

        Returns:
            An OnChainCovenant if a covenant exists for the facility,
            or None if no covenant has been published yet.
        """
        ...