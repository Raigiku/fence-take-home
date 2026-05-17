"""Integration test — SmartContractCovenantAnchor.get_covenant().

Verifies that covenant data written on-chain via anchor() can be
read back via get_covenant() and matches the original values.

Requires a running Anvil instance with a deployed CovenantAnchor contract.
Configuration is loaded from backend/.env (see backend/.env.example).
"""

import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from dotenv import load_dotenv
from web3 import Web3

from lib.covenants.internal.anchor_smart_contract import SmartContractCovenantAnchor
from lib.covenants.models import (
    CovenantReport,
    CovenantStatus,
    CovenantSummary,
)

# Load .env from the backend/ directory
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Anvil default account (index 0)
ANVIL_PRIVATE_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
ANVIL_RPC_URL = "http://127.0.0.1:8545"


def _get_contract_address() -> str:
    """Get the deployed contract address from env, or skip the test."""
    address = os.environ.get("COVENANT_ANCHOR_CONTRACT_ADDRESS", "")
    if not address:
        pytest.skip(
            "COVENANT_ANCHOR_CONTRACT_ADDRESS not set — run with Anvil + deployed contract"
        )
    return address


def _make_anchor(contract_address: str) -> SmartContractCovenantAnchor:
    """Create a SmartContractCovenantAnchor wired to the local Anvil node."""
    return SmartContractCovenantAnchor(
        rpc_url=os.environ.get("ANVIL_RPC_URL", ANVIL_RPC_URL),
        private_key=os.environ.get("ANVIL_PRIVATE_KEY", ANVIL_PRIVATE_KEY),
        contract_address=contract_address,
    )


def test_get_covenant_returns_none_when_no_covenant_published() -> None:
    """get_covenant returns None for a facility that has never been published."""
    contract_address = _get_contract_address()
    anchor = _make_anchor(contract_address)

    # Use a facility ID that has never been used on this contract
    result = anchor.get_covenant("facility-never-published")
    assert result is None


def test_get_covenant_returns_data_after_anchor() -> None:
    """get_covenant returns the on-chain rate and hash after anchor() is called."""
    contract_address = _get_contract_address()
    anchor = _make_anchor(contract_address)

    # Use a unique facility ID to avoid collisions with other tests
    facility_id = "facility-get-cov-test"

    report = CovenantReport(
        id="rpt-get-covenant-001",
        facility_id=facility_id,
        computed_at=datetime.now(timezone.utc),
        effective_rate=Decimal("0.1933"),
        status=CovenantStatus.COMPLIANT,
        threshold=Decimal("0.22"),
        breach_consequence="New disbursements are paused",
        summary=CovenantSummary(
            total_assets_evaluated=2,
            assets_included=2,
            assets_excluded=0,
        ),
        included_assets=["asset-1", "asset-2"],
    )

    # Publish on-chain
    receipt = anchor.anchor(report)

    # Read back via get_covenant
    on_chain = anchor.get_covenant(facility_id)

    # Assert — on-chain data matches what was published
    assert on_chain is not None
    assert on_chain.rate == report.effective_rate
    assert on_chain.timestamp > 0

    # The on-chain hash is keccak256 of the SHA-256 report hash
    # (the contract stores keccak256(reportHash), not the raw hash)
    expected_on_chain_hash = Web3.keccak(hexstr=receipt.on_chain_hash).hex()
    assert on_chain.report_hash == expected_on_chain_hash


def test_get_covenant_overwrites_when_same_facility_reanchored() -> None:
    """get_covenant returns the latest data when the same facility is re-anchored."""
    contract_address = _get_contract_address()
    anchor = _make_anchor(contract_address)

    facility_id = "facility-overwrite-test"

    # First anchor
    report_v1 = CovenantReport(
        id="rpt-overwrite-v1",
        facility_id=facility_id,
        computed_at=datetime.now(timezone.utc),
        effective_rate=Decimal("0.15"),
        status=CovenantStatus.COMPLIANT,
        threshold=Decimal("0.22"),
        breach_consequence="New disbursements are paused",
        summary=CovenantSummary(
            total_assets_evaluated=1,
            assets_included=1,
            assets_excluded=0,
        ),
        included_assets=["asset-1"],
    )
    anchor.anchor(report_v1)

    # Second anchor with a different rate
    report_v2 = CovenantReport(
        id="rpt-overwrite-v2",
        facility_id=facility_id,
        computed_at=datetime.now(timezone.utc),
        effective_rate=Decimal("0.21"),
        status=CovenantStatus.COMPLIANT,
        threshold=Decimal("0.22"),
        breach_consequence="New disbursements are paused",
        summary=CovenantSummary(
            total_assets_evaluated=1,
            assets_included=1,
            assets_excluded=0,
        ),
        included_assets=["asset-1"],
    )
    anchor.anchor(report_v2)

    # Read back — should return the latest (v2) data
    on_chain = anchor.get_covenant(facility_id)

    assert on_chain is not None
    assert on_chain.rate == Decimal("0.21")
    assert on_chain.timestamp > 0