"""No-op covenant anchor for testing and environments without a blockchain.

Returns a placeholder AnchorReceipt with empty values. Use this in tests
or when Anvil is not available.
"""

from __future__ import annotations

from decimal import Decimal

from lib.covenants.models import AnchorReceipt, CovenantReport, OnChainCovenant


class NoOpCovenantAnchor:
    """Publishes nothing — returns a placeholder receipt.

    Use in tests or when no blockchain is available. The empty tx_hash
    signals that the report was not published on-chain.
    """

    def anchor(self, report: CovenantReport) -> AnchorReceipt:
        """Return a placeholder receipt with no on-chain data.

        Args:
            report: The covenant report (ignored).

        Returns:
            An AnchorReceipt with empty values.
        """
        return AnchorReceipt(tx_hash="", block_number=0, on_chain_hash="", on_chain_rate=Decimal("0"))

    def get_covenant(self, facility_id: str) -> OnChainCovenant | None:
        """Return None — no blockchain available to read from.

        Args:
            facility_id: The facility identifier (ignored).

        Returns:
            None, since no blockchain is available.
        """
        return None