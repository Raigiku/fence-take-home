"""Unit tests for DefaultCovenantStore."""

from datetime import datetime, timezone
from decimal import Decimal

from lib.covenants.internal.anchor_noop import NoOpCovenantAnchor
from lib.covenants.internal.repository_inmemory import InMemoryCovenantRepository
from lib.covenants.internal.store_default import DefaultCovenantStore
from lib.covenants.models import (
    AnchorReceipt,
    CovenantReport,
    CovenantStatus,
    CovenantSummary,
    OnChainCovenant,
)
from lib.errors import AnchorError


def _make_report(
    report_id: str = "rpt-001",
    facility_id: str = "facility-a",
) -> CovenantReport:
    """Create a minimal CovenantReport for testing."""
    return CovenantReport(
        id=report_id,
        facility_id=facility_id,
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


class _FailingAnchor:
    """An anchor that always raises AnchorError, for testing error handling."""

    def anchor(self, report: CovenantReport) -> AnchorReceipt:
        raise AnchorError("Anvil is not running")

    def get_covenant(self, facility_id: str) -> OnChainCovenant | None:
        return None


class TestDefaultCovenantStoreSave:
    """Tests for DefaultCovenantStore.save()."""

    def test_save_persists_report_to_repository(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        report = _make_report()
        store.save(report)
        retrieved = store.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.id == "rpt-001"

    def test_save_returns_report_id(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        report = _make_report()
        result = store.save(report)
        assert result == "rpt-001"

    def test_save_attaches_anchor_receipt(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        report = _make_report()
        store.save(report)
        retrieved = store.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.anchor_receipt is not None
        assert retrieved.anchor_receipt.tx_hash == ""

    def test_save_still_persists_when_anchor_fails(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = _FailingAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        report = _make_report()
        store.save(report)
        # Report should still be saved even though anchor failed
        retrieved = store.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.id == "rpt-001"

    def test_save_report_has_no_anchor_receipt_when_anchor_fails(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = _FailingAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        report = _make_report()
        store.save(report)
        retrieved = store.get_report("rpt-001")
        assert retrieved is not None
        # No anchor receipt because the anchor failed
        assert retrieved.anchor_receipt is None


class TestDefaultCovenantStoreGetReport:
    """Tests for DefaultCovenantStore.get_report()."""

    def test_get_report_returns_none_when_not_found(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        result = store.get_report("nonexistent")
        assert result is None

    def test_get_report_delegates_to_repository(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        report = _make_report()
        store.save(report)
        retrieved = store.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.id == "rpt-001"


class TestDefaultCovenantStoreListReports:
    """Tests for DefaultCovenantStore.list_reports()."""

    def test_list_reports_returns_empty_when_none_saved(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        result = store.list_reports()
        assert result == []

    def test_list_reports_returns_all_reports(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        store.save(_make_report(report_id="rpt-001", facility_id="facility-a"))
        store.save(_make_report(report_id="rpt-002", facility_id="facility-b"))
        result = store.list_reports()
        assert len(result) == 2

    def test_list_reports_filters_by_facility_id(self) -> None:
        repo = InMemoryCovenantRepository()
        anchor = NoOpCovenantAnchor()
        store = DefaultCovenantStore(repository=repo, anchor=anchor)
        store.save(_make_report(report_id="rpt-001", facility_id="facility-a"))
        store.save(_make_report(report_id="rpt-002", facility_id="facility-b"))
        store.save(_make_report(report_id="rpt-003", facility_id="facility-a"))
        result = store.list_reports(facility_id="facility-a")
        assert len(result) == 2
        assert all(r.facility_id == "facility-a" for r in result)