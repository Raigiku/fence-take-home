"""Unit tests for InMemoryCovenantRepository."""

from datetime import datetime, timezone
from decimal import Decimal

from lib.covenants.internal.repository_inmemory import InMemoryCovenantRepository
from lib.covenants.models import (
    AnchorReceipt,
    CovenantReport,
    CovenantStatus,
    CovenantSummary,
)


def _make_report(
    report_id: str = "rpt-001",
    facility_id: str = "facility-a",
    anchor_receipt: AnchorReceipt | None = None,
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
        anchor_receipt=anchor_receipt,
    )


class TestInMemoryCovenantRepositorySave:
    """Tests for InMemoryCovenantRepository.save()."""

    def test_save_returns_report_id(self) -> None:
        repo = InMemoryCovenantRepository()
        report = _make_report(report_id="rpt-001")
        result = repo.save(report)
        assert result == "rpt-001"

    def test_save_stores_report(self) -> None:
        repo = InMemoryCovenantRepository()
        report = _make_report(report_id="rpt-001")
        repo.save(report)
        retrieved = repo.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.id == "rpt-001"

    def test_save_overwrites_existing_report(self) -> None:
        repo = InMemoryCovenantRepository()
        report_v1 = _make_report(report_id="rpt-001", facility_id="facility-a")
        report_v2 = _make_report(report_id="rpt-001", facility_id="facility-b")
        repo.save(report_v1)
        repo.save(report_v2)
        retrieved = repo.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.facility_id == "facility-b"

    def test_save_preserves_anchor_receipt(self) -> None:
        repo = InMemoryCovenantRepository()
        receipt = AnchorReceipt(
            tx_hash="0xabc123",
            block_number=42,
            on_chain_hash="a3f2c9",
            on_chain_rate=Decimal("19.85"),
        )
        report = _make_report(report_id="rpt-001", anchor_receipt=receipt)
        repo.save(report)
        retrieved = repo.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.anchor_receipt is not None
        assert retrieved.anchor_receipt.tx_hash == "0xabc123"


class TestInMemoryCovenantRepositoryGetReport:
    """Tests for InMemoryCovenantRepository.get_report()."""

    def test_get_report_returns_none_when_not_found(self) -> None:
        repo = InMemoryCovenantRepository()
        result = repo.get_report("nonexistent")
        assert result is None

    def test_get_report_returns_stored_report(self) -> None:
        repo = InMemoryCovenantRepository()
        report = _make_report(report_id="rpt-001")
        repo.save(report)
        retrieved = repo.get_report("rpt-001")
        assert retrieved is not None
        assert retrieved.id == "rpt-001"
        assert retrieved.effective_rate == Decimal("0.1929")


class TestInMemoryCovenantRepositoryListReports:
    """Tests for InMemoryCovenantRepository.list_reports()."""

    def test_list_reports_returns_empty_when_none_saved(self) -> None:
        repo = InMemoryCovenantRepository()
        result = repo.list_reports()
        assert result == []

    def test_list_reports_returns_all_reports(self) -> None:
        repo = InMemoryCovenantRepository()
        repo.save(_make_report(report_id="rpt-001", facility_id="facility-a"))
        repo.save(_make_report(report_id="rpt-002", facility_id="facility-b"))
        result = repo.list_reports()
        assert len(result) == 2

    def test_list_reports_filters_by_facility_id(self) -> None:
        repo = InMemoryCovenantRepository()
        repo.save(_make_report(report_id="rpt-001", facility_id="facility-a"))
        repo.save(_make_report(report_id="rpt-002", facility_id="facility-b"))
        repo.save(_make_report(report_id="rpt-003", facility_id="facility-a"))
        result = repo.list_reports(facility_id="facility-a")
        assert len(result) == 2
        assert all(r.facility_id == "facility-a" for r in result)

    def test_list_reports_returns_empty_for_unknown_facility(self) -> None:
        repo = InMemoryCovenantRepository()
        repo.save(_make_report(report_id="rpt-001", facility_id="facility-a"))
        result = repo.list_reports(facility_id="facility-unknown")
        assert result == []