"""Unit tests for NoOpCovenantAnchor."""

from datetime import datetime, timezone
from decimal import Decimal

from lib.covenants.internal.anchor_noop import NoOpCovenantAnchor
from lib.covenants.models import (
    CovenantReport,
    CovenantStatus,
    CovenantSummary,
)


def _make_report() -> CovenantReport:
    """Create a minimal CovenantReport for testing."""
    return CovenantReport(
        id="rpt-001",
        facility_id="facility-a",
        computed_at=datetime.now(timezone.utc),
        effective_rate=Decimal("0.1929"),
        status=CovenantStatus.COMPLIANT,
        threshold=Decimal("0.22"),
        breach_consequence="New disbursements are paused",
        summary=CovenantSummary(
            total_assets_evaluated=3,
            assets_included=2,
            assets_excluded=1,
        ),
        included_assets=["A1", "A2"],
    )


class TestNoOpCovenantAnchor:
    """Tests for NoOpCovenantAnchor.anchor()."""

    def test_anchor_returns_receipt_with_empty_tx_hash(self) -> None:
        anchor = NoOpCovenantAnchor()
        report = _make_report()
        receipt = anchor.anchor(report)
        assert receipt.tx_hash == ""

    def test_anchor_returns_receipt_with_zero_block_number(self) -> None:
        anchor = NoOpCovenantAnchor()
        report = _make_report()
        receipt = anchor.anchor(report)
        assert receipt.block_number == 0

    def test_anchor_returns_receipt_with_empty_on_chain_hash(self) -> None:
        anchor = NoOpCovenantAnchor()
        report = _make_report()
        receipt = anchor.anchor(report)
        assert receipt.on_chain_hash == ""

    def test_anchor_returns_receipt_with_zero_on_chain_rate(self) -> None:
        anchor = NoOpCovenantAnchor()
        report = _make_report()
        receipt = anchor.anchor(report)
        assert receipt.on_chain_rate == Decimal("0")

    def test_anchor_does_not_raise(self) -> None:
        anchor = NoOpCovenantAnchor()
        report = _make_report()
        # Should never raise — this is the whole point of NoOp
        anchor.anchor(report)