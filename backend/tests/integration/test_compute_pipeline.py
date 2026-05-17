"""Integration test — full compute pipeline with real implementations.

Wires up the actual service, facility provider, repository, and anchor
to verify that all components work together end-to-end.

Requires a running Anvil instance with a deployed CovenantAnchor contract.
Configuration is loaded from backend/.env (see backend/.env.example).
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from lib.covenants.internal.anchor_smart_contract import SmartContractCovenantAnchor
from lib.covenants.internal.repository_inmemory import InMemoryCovenantRepository
from lib.covenants.internal.store_default import DefaultCovenantStore
from lib.covenants.models import CovenantStatus
from lib.facilities.internal.provider_inmemory import InMemoryFacilityProvider
from apps.rest_api.covenants.compute.service import ComputeCovenantService

# Load .env from the backend/ directory
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Anvil default account (index 0)
ANVIL_PRIVATE_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
ANVIL_RPC_URL = "http://127.0.0.1:8545"


def _get_contract_address() -> str:
    """Get the deployed contract address from env, or skip the test."""
    address = os.environ.get("COVENANT_ANCHOR_CONTRACT_ADDRESS", "")
    if not address:
        pytest.skip("COVENANT_ANCHOR_CONTRACT_ADDRESS not set — run with Anvil + deployed contract")
    return address


def test_compute_happy_path_educa_with_smart_contract_anchor() -> None:
    """Full pipeline: raw assets → compute → persist → anchor on-chain."""
    contract_address = _get_contract_address()

    # Arrange — wire up real implementations including on-chain anchor
    provider = InMemoryFacilityProvider()
    repository = InMemoryCovenantRepository()
    anchor = SmartContractCovenantAnchor(
        rpc_url=os.environ.get("ANVIL_RPC_URL", ANVIL_RPC_URL),
        private_key=os.environ.get("ANVIL_PRIVATE_KEY", ANVIL_PRIVATE_KEY),
        contract_address=contract_address,
    )
    store = DefaultCovenantStore(repository=repository, anchor=anchor)
    service = ComputeCovenantService(facility_provider=provider, store=store)

    raw_assets = [
        {
            "external_id": "asset-1",
            "asset_class": "education",
            "status": "open",
            "is_eligible": True,
            "loan_status": "current",
            "interest_rate_percentage": 18.0,
            "outstanding_amount": 100_000,
        },
        {
            "external_id": "asset-2",
            "asset_class": "education",
            "status": "open",
            "is_eligible": True,
            "loan_status": "current",
            "interest_rate_percentage": 20.0,
            "outstanding_amount": 200_000,
        },
    ]

    # Act
    report = service.compute(facility_id="facility-a", raw_assets=raw_assets)

    # Assert — report fields
    assert report.facility_id == "facility-a"
    assert report.status == CovenantStatus.COMPLIANT
    assert report.effective_rate > 0
    assert report.threshold > 0
    assert report.breach_consequence != ""
    assert report.summary.total_assets_evaluated == 2
    assert report.summary.assets_included == 2
    assert report.summary.assets_excluded == 0
    assert len(report.included_assets) == 2
    assert len(report.excluded_assets) == 0
    assert len(report.raw_portfolio) == 2

    # Assert — anchor receipt is on the persisted version with real on-chain data
    persisted = repository.get_report(report.id)
    assert persisted is not None
    assert persisted.anchor_receipt is not None
    assert persisted.anchor_receipt.tx_hash != ""
    assert persisted.anchor_receipt.block_number > 0
    assert persisted.anchor_receipt.on_chain_hash != ""

    # Assert — the hash was actually published on-chain
    assert anchor.transaction_exists(persisted.anchor_receipt.tx_hash)

    # Assert — the effective rate was stored on-chain
    assert persisted.anchor_receipt.on_chain_rate == report.effective_rate

    # Assert — persisted in repository
    assert persisted.id == report.id
    assert persisted.facility_id == "facility-a"

    # Assert — listed in repository
    reports = repository.list_reports(facility_id="facility-a")
    assert len(reports) == 1
    assert reports[0].id == report.id