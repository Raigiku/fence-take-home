"""Shared dependency instances for the REST API.

All routes import from this module so they share the same state.
Swap these for different implementations in production.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

from lib.covenants.internal.anchor_smart_contract import SmartContractCovenantAnchor
from lib.covenants.internal.repository_inmemory import InMemoryCovenantRepository
from lib.covenants.internal.store_default import DefaultCovenantStore
from lib.facilities.internal.provider_inmemory import InMemoryFacilityProvider

# Load .env from the backend/ directory
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

# Single shared instances — all routes see the same data
facility_provider = InMemoryFacilityProvider()
repository = InMemoryCovenantRepository()
anchor = SmartContractCovenantAnchor(
    rpc_url=os.environ.get("ANVIL_RPC_URL", "http://127.0.0.1:8545"),
    private_key=os.environ.get(
        "ANVIL_PRIVATE_KEY",
        "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80",
    ),
    contract_address=os.environ.get("COVENANT_ANCHOR_CONTRACT_ADDRESS", ""),
)
store = DefaultCovenantStore(repository=repository, anchor=anchor)