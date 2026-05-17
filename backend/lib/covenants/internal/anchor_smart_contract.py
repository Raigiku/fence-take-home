from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from eth_typing import HexStr
from web3 import Web3
from web3.contract import Contract
from web3.exceptions import ContractLogicError, TransactionNotFound

from lib.covenants.models import AnchorReceipt, CovenantReport, OnChainCovenant
from lib.errors import AnchorError


class SmartContractCovenantAnchor:
    """Publishes covenant reports on an Ethereum-compatible chain.

    Stores both the effective interest rate and the report hash on-chain so
    that both Capital Providers and Asset Originators can independently verify
    the rate. The SHA-256 hash enables tamper-proof verification of the full
    report data off-chain.

    The contract must be deployed separately (e.g. via forge create) and its
    address passed to the constructor.
    """

    # Scale factor for converting a float rate (e.g. 19.85) to uint256.
    # Solidity doesn't have floating-point, so we store rate × 1e18.
    RATE_SCALE = 10**18

    def __init__(
        self,
        rpc_url: str = "http://127.0.0.1:8545",
        private_key: str = "",
        contract_address: str = "",
    ) -> None:
        """Initialize the smart contract anchor.

        Args:
            rpc_url: JSON-RPC endpoint URL (default: local Anvil).
            private_key: Hex-encoded private key for signing transactions.
            contract_address: Hex-encoded address of the deployed contract.
        """
        if not contract_address:
            msg = "contract_address is required — deploy the contract first (e.g. forge create)"
            raise AnchorError(msg)

        self._w3 = Web3(Web3.HTTPProvider(rpc_url))
        self._private_key = private_key
        self._account = self._w3.eth.account.from_key(private_key)
        self._contract: Contract | None = None
        self._contract_address = contract_address

    def _get_contract(self) -> Contract:
        """Get the CovenantAnchor contract instance."""
        if self._contract is not None:
            return self._contract

        self._contract = self._w3.eth.contract(
            address=Web3.to_checksum_address(self._contract_address),
            abi=COVENANT_ANCHOR_ABI,
        )
        return self._contract

    def anchor(self, report: CovenantReport) -> AnchorReceipt:
        """Publish a covenant report on-chain and return a receipt.

        Stores the effective rate and the report hash on-chain so both
        parties can independently verify the rate.

        Args:
            report: The covenant report to publish.

        Returns:
            An AnchorReceipt with the on-chain transaction details.

        Raises:
            AnchorError: If the on-chain transaction fails.
        """
        # 1. Compute the report hash
        report_hash = _hash_report(report)
        report_hash_bytes32 = Web3.keccak(report_hash)

        # 2. Encode facility_id as bytes32 (left-padded)
        facility_id_bytes32 = _encode_facility_id(report.facility_id)

        # 3. Scale the effective rate to uint256 (rate × 1e18)
        rate_uint256 = int(report.effective_rate * self.RATE_SCALE)

        # 4. Submit the rate and hash on-chain
        contract = self._get_contract()
        try:
            tx = contract.functions.publishCovenant(
                facility_id_bytes32,
                rate_uint256,
                report_hash_bytes32,
            ).build_transaction(
                {
                    "from": self._account.address,
                    "nonce": self._w3.eth.get_transaction_count(self._account.address),
                }
            )
            signed = self._w3.eth.account.sign_transaction(tx, private_key=self._private_key)
            tx_hash = self._w3.eth.send_raw_transaction(signed.raw_transaction)
            tx_receipt = self._w3.eth.wait_for_transaction_receipt(tx_hash)
        except (ContractLogicError, Exception) as exc:
            msg = f"Failed to anchor covenant on-chain: {exc}"
            raise AnchorError(msg) from exc

        if tx_receipt.get("status") != 1:
            msg = f"Transaction reverted (status={tx_receipt.get('status')})"
            raise AnchorError(msg)

        # 5. Build and return the receipt
        return AnchorReceipt(
            tx_hash=tx_receipt["transactionHash"].hex(),
            block_number=tx_receipt["blockNumber"],
            on_chain_hash=report_hash.hex(),
            on_chain_rate=report.effective_rate,
        )    
    
    def transaction_exists(self, tx_hash: str) -> bool:
        """Check whether a transaction exists on-chain.

        Args:
            tx_hash: Hex-encoded transaction hash.

        Returns:
            True if the transaction receipt is found, False otherwise.
        """
        try:
            q = self._w3.eth.get_transaction_receipt(HexStr(tx_hash))
        except TransactionNotFound:
            return False
        return True

    def get_covenant(self, facility_id: str) -> OnChainCovenant | None:
        """Read the on-chain covenant data for a facility.

        Calls the contract's covenants(bytes32) view function to retrieve
        the rate, report hash, and timestamp stored on-chain.

        Args:
            facility_id: The facility identifier (e.g. "facility-a").

        Returns:
            An OnChainCovenant if a covenant exists for the facility,
            or None if no covenant has been published yet (timestamp == 0).
        """
        facility_id_bytes32 = _encode_facility_id(facility_id)
        contract = self._get_contract()
        rate_uint256, report_hash_bytes32, timestamp = contract.functions.covenants(
            facility_id_bytes32
        ).call()

        # A zero timestamp means no covenant has been published for this facility
        if timestamp == 0:
            return None

        return OnChainCovenant(
            rate=Decimal(rate_uint256) / Decimal(str(self.RATE_SCALE)),
            report_hash=report_hash_bytes32.hex(),
            timestamp=timestamp,
        )


# Minimal ABI for the CovenantAnchor contract.
COVENANT_ANCHOR_ABI: list[dict[str, Any]] = [
    {
        "inputs": [
            {"name": "facilityId", "type": "bytes32"},
            {"name": "rate", "type": "uint256"},
            {"name": "reportHash", "type": "bytes32"},
        ],
        "name": "publishCovenant",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "facilityId", "type": "bytes32"},
            {"indexed": False, "name": "rate", "type": "uint256"},
            {"indexed": True, "name": "reportHash", "type": "bytes32"},
            {"indexed": False, "name": "timestamp", "type": "uint256"},
        ],
        "name": "CovenantPublished",
        "type": "event",
    },
    {
        "inputs": [{"name": "", "type": "bytes32"}],
        "name": "covenants",
        "outputs": [
            {"name": "rate", "type": "uint256"},
            {"name": "reportHash", "type": "bytes32"},
            {"name": "timestamp", "type": "uint256"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
]


def _encode_facility_id(facility_id: str) -> bytes:
    """Encode a facility ID string as a left-padded bytes32 value.

    Solidity bytes32 is left-padded. For example, "EDUCA" becomes
    0x45445543410000...00 (32 bytes total).

    Args:
        facility_id: The facility identifier string (max 32 chars).

    Returns:
        The 32-byte encoded value.

    Raises:
        ValueError: If the facility ID exceeds 32 bytes.
    """
    encoded = facility_id.encode("utf-8")
    if len(encoded) > 32:
        msg = f"facility_id exceeds 32 bytes: {facility_id!r}"
        raise ValueError(msg)
    return encoded.ljust(32, b"\x00")


def _hash_report(report: CovenantReport) -> bytes:
    """Compute SHA-256 hash of the canonical JSON representation of a report.

    The canonical form is a sorted JSON string of ALL report fields except
    anchor_receipt (which is added after hashing). Every field is included
    so that any tampering — even with derived fields like status or summary —
    breaks the hash. Gas cost is the same regardless of how many fields are
    hashed since only the 32-byte hash is stored on-chain.
    """
    data = {
        "id": report.id,
        "facility_id": report.facility_id,
        "computed_at": report.computed_at.isoformat(),
        "effective_rate": str(report.effective_rate),
        "status": report.status.value,
        "threshold": str(report.threshold),
        "breach_consequence": report.breach_consequence,
        "summary": asdict(report.summary),
        "included_assets": report.included_assets,
        "excluded_assets": [
            {"external_id": e.external_id, "reasons": e.reasons}
            for e in report.excluded_assets
        ],
        "raw_portfolio": report.raw_portfolio,
    }
    canonical_json = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical_json.encode("utf-8")).digest()




