# Implementation Plan: Split CovenantStore into CovenantRepository + CovenantAnchor

## Goal

Split the current `CovenantStore` protocol into two distinct abstractions — `CovenantRepository` (for full report persistence, queries, dashboards) and `CovenantAnchor` (for on-chain hash anchoring) — then compose them inside a `DefaultCovenantStore` implementation that calls both sinks internally, so the service layer stays simple.

---

## Part 1: For Human Review

> Review this section and approve, adjust, or add items. Skip Part 2 — that's for the AI.

### Core Behavior
- `CovenantStore.save()` continues to work exactly as it does today — the service calls `store.save(report)` and gets back a report ID
- Internally, that `save()` now calls **both** a repository (to persist the full report) and an anchor (to stamp the hash on-chain)
- `CovenantStore.get_report()` and `list_reports()` delegate to the repository only — no blockchain calls for reads
- The smart contract store is no longer a `CovenantStore` — it becomes a `CovenantAnchor` implementation
- The in-memory store becomes a `CovenantRepository` implementation (for testing only)
- A new `DefaultCovenantStore` composes a repository + anchor and satisfies the `CovenantStore` protocol
- Production uses `SqliteCovenantRepository` for persistence; testing uses `InMemoryCovenantRepository`
- Runtime anchor uses `SmartContractCovenantAnchor` pointed at a local Anvil node (Foundry's sandbox Ethereum chain). Anvil is zero-config, pre-funded, and runs locally.

### Edge Cases
- If the repository save succeeds but the anchor fails, the report is still persisted locally but not anchored on-chain. The store should **not** roll back the repository save — the report is still valid, just unanchored. The anchor failure raises `AnchorError` so the caller knows.
- If Anvil is not running, the `SmartContractCovenantAnchor` will raise `AnchorError` on `anchor()`. The `DefaultCovenantStore` catches this and still saves the report to the repository — the report is valid, just not anchored on-chain.
- If `save()` is called twice for the same report ID, the repository should overwrite (idempotent) and the anchor should re-anchor (the contract will enforce one-anchor-per-report in the future, but for now it just emits another event).

### Error Handling
- When the repository fails → raise `RepositoryError` immediately, report is not saved anywhere
- When the anchor fails → raise `AnchorError`. The report is still saved in the repository, but the caller is informed that anchoring failed.
- When both fail → raise `RepositoryError` (it's the primary sink)
- Exception names encode the **domain concept** (repository, anchor), not the implementation (sqlite, smart-contract). A `RepositoryError` is raised whether the backing store is SQLite, Postgres, or in-memory.

### Risks
- **Breaking change**: All current `CovenantStore` type hints need updating. The protocol signature stays the same, but implementations change.
- **The `SmartContractCovenantStore` currently does both jobs** (local dict + on-chain). It needs to be decomposed — the local dict part moves to `InMemoryCovenantRepository`, the on-chain part becomes `SmartContractCovenantAnchor`.
- **The `raw_portfolio` hack**: The current `SmartContractCovenantStore.save()` mutates `raw_portfolio` to inject `_on_chain_tx_hash` and `_on_chain_block_number`. This is a code smell — on-chain metadata should live in a separate field on `CovenantReport`, not be stuffed into `raw_portfolio`. This plan adds an `anchor_receipt` field to `CovenantReport`.
- **SQLite concurrency**: SQLite is file-based and has write-lock contention under concurrent writes. For a single-process deployment (typical for Fence's scale), this is fine.

### Open Questions
- ~~Should the `CovenantAnchor.anchor()` return an `AnchorReceipt` dataclass or mutate the report in-place?~~ **Decided: return `AnchorReceipt` — cleaner, no mutation.**

### What This Does NOT Do
- Does not add IPFS CID anchoring (out of scope — discussed but deferred)
- Does not add the one-anchor-per-report Solidity constraint (future work)
- Does not change the REST API response shape (except adding `anchorReceipt` field if present)

---

## Part 2: Technical Plan (for AI agents — human can skip)

### Reference Implementations
- `lib/covenants/store.py` — current `CovenantStore` protocol (the interface we're splitting)
- `lib/covenants/internal/store_inmemory.py` — current `InMemoryCovenantStore` (becomes `InMemoryCovenantRepository`)
- `lib/covenants/internal/store_smart_contract.py` — current `SmartContractCovenantStore` (decomposed into anchor + removed local dict)
- `lib/facilities/provider.py` — `FacilityProvider` protocol (good reference for how we define protocols in this codebase)
- `lib/errors.py` — error hierarchy (add `RepositoryError` and `AnchorError` here)

### Changes

#### 1. Add `AnchorReceipt` model to `lib/covenants/models.py`
- **File**: `lib/covenants/models.py`
- **What**: Add a new `AnchorReceipt` frozen dataclass:
  ```python
  @dataclass(frozen=True)
  class AnchorReceipt:
      """Receipt from on-chain anchoring, proving a report hash was published."""
      tx_hash: str
      block_number: int
      on_chain_hash: str  # hex-encoded SHA-256 hash
  ```
- **What**: Add an optional `anchor_receipt` field to `CovenantReport`:
  ```python
  anchor_receipt: AnchorReceipt | None = None
  ```
- **Pattern**: Follow existing `CovenantSummary` and `CovenantReport` patterns (frozen dataclass, typed fields)
- **Notes**: `anchor_receipt` defaults to `None` so existing code that creates `CovenantReport` without anchoring still works.

#### 2. Create `CovenantRepository` protocol in `lib/covenants/repository.py`
- **File**: `lib/covenants/repository.py` (new file)
- **What**: Extract the read/write protocol from `CovenantStore`:
  ```python
  class CovenantRepository(Protocol):
      def save(self, report: CovenantReport) -> str: ...
      def get_report(self, report_id: str) -> CovenantReport | None: ...
      def list_reports(self, facility_id: str | None = None) -> list[CovenantReport]: ...
  ```
- **Pattern**: Follow `FacilityProvider` protocol pattern (`lib/facilities/provider.py`)
- **Notes**: This is the same interface as the current `CovenantStore` — just renamed to make the intent clear.

#### 3. Create `CovenantAnchor` protocol in `lib/covenants/anchor.py`
- **File**: `lib/covenants/anchor.py` (new file)
- **What**: Define the anchor protocol:
  ```python
  class CovenantAnchor(Protocol):
      def anchor(self, report: CovenantReport) -> AnchorReceipt: ...
  ```
- **Pattern**: Follow `FacilityProvider` protocol pattern
- **Notes**: Single method. `anchor()` takes a report, returns an `AnchorReceipt`. No reads — that's the repository's job.

#### 4. Rename `InMemoryCovenantStore` → `InMemoryCovenantRepository`
- **File**: `lib/covenants/internal/store_inmemory.py` → rename to `lib/covenants/internal/repository_inmemory.py`
- **What**: Rename the class. No logic changes. It already implements the repository interface perfectly.
- **Pattern**: Follow existing naming (`provider_inmemory.py` → `InMemoryFacilityProvider`)
- **Notes**: Update `__init__.py` exports. This impl is for **testing only** — production uses SQLite.

#### 5. Create `SqliteCovenantRepository` in `lib/covenants/internal/repository_sqlite.py`
- **File**: `lib/covenants/internal/repository_sqlite.py` (new file)
- **What**: Production repository backed by SQLite. Stores `CovenantReport` as JSON in a single `covenant_reports` table. Key columns: `id` (PK), `facility_id`, `computed_at`, `report_json` (full serialized report).
  ```python
  class SqliteCovenantRepository:
      def __init__(self, db_path: str = "covenants.db") -> None:
          self._conn = sqlite3.connect(db_path)
          self._conn.row_factory = sqlite3.Row
          self._init_schema()

      def _init_schema(self) -> None: ...
      def save(self, report: CovenantReport) -> str: ...
      def get_report(self, report_id: str) -> CovenantReport | None: ...
      def list_reports(self, facility_id: str | None = None) -> list[CovenantReport]: ...
  ```
- **Pattern**: Standard SQLite repository pattern. Serialize `CovenantReport` to JSON for storage, deserialize on read.
- **Notes**: 
  - Use `sqlite3` from stdlib — no extra dependency.
  - `save()` uses `INSERT OR REPLACE` for idempotency.
  - `list_reports()` uses `WHERE facility_id = ?` when filtered, `SELECT *` otherwise.
  - `get_report()` and `list_reports()` deserialize JSON back to `CovenantReport` dataclass.
  - Raises `RepositoryError` on any DB failure (connection, constraint, etc.).

#### 6. Refactor `SmartContractCovenantStore` → `SmartContractCovenantAnchor`
- **File**: `lib/covenants/internal/store_smart_contract.py` → rename to `lib/covenants/internal/anchor_smart_contract.py`
- **What**: 
  - Remove the `_reports` dict and all read methods (`get_report`, `list_reports`)
  - Remove the `raw_portfolio` mutation hack (injecting `_on_chain_tx_hash` etc.)
  - Change `save()` → `anchor()` returning `AnchorReceipt`
  - Keep `_hash_report()`, `deploy_contract()`, `COVENANT_ANCHOR_ABI`
  - Constructor stays the same (rpc_url, private_key, contract_address, bytecode)
  - Rename `SmartContractStoreError` → `AnchorError` (use the domain error, not impl-specific)
- **Pattern**: Follow `CovenantAnchor` protocol
- **Notes**: The `anchor()` method builds the `AnchorReceipt` from the tx receipt instead of mutating the report.

#### 7. Create `NoOpCovenantAnchor` in `lib/covenants/internal/anchor_noop.py`
- **File**: `lib/covenants/internal/anchor_noop.py` (new file)
- **What**: A no-op anchor that returns a placeholder receipt:
  ```python
  class NoOpCovenantAnchor:
      def anchor(self, report: CovenantReport) -> AnchorReceipt:
          return AnchorReceipt(tx_hash="", block_number=0, on_chain_hash="")
  ```
- **Pattern**: Similar to how `InMemoryFacilityProvider` provides a simple in-memory impl
- **Notes**: Used in tests where no blockchain is needed. The empty `tx_hash` signals "not anchored on-chain". The runtime uses `SmartContractCovenantAnchor` with Anvil.

#### 8. Create `DefaultCovenantStore` in `lib/covenants/internal/store_default.py`
- **File**: `lib/covenants/internal/store_default.py` (new file)
- **What**: Compose repository + anchor into a single `CovenantStore`:
  ```python
  class DefaultCovenantStore:
      def __init__(self, repository: CovenantRepository, anchor: CovenantAnchor) -> None:
          self._repository = repository
          self._anchor = anchor

      def save(self, report: CovenantReport) -> str:
          # 1. Anchor on-chain first
          try:
              receipt = self._anchor.anchor(report)
              report = replace(report, anchor_receipt=receipt)
          except AnchorError:
              # Log the failure but don't block the save
              # TODO: add proper logging
              pass
          # 2. Persist to repository
          return self._repository.save(report)

      def get_report(self, report_id: str) -> CovenantReport | None:
          return self._repository.get_report(report_id)

      def list_reports(self, facility_id: str | None = None) -> list[CovenantReport]:
          return self._repository.list_reports(facility_id=facility_id)
  ```
- **Pattern**: Composition pattern — delegates to the two injected dependencies
- **Notes**: 
  - Named `DefaultCovenantStore` (not `DualCovenantStore`) because the name should not encode how many sinks are inside. Future operations may be added.
  - The `save()` method anchors first, then persists. If anchoring fails, the report is still saved (without `anchor_receipt`). This is intentional — a missing anchor receipt means "not yet anchored" and can be retried.
  - Catches `AnchorError` specifically (not bare `Exception`) so unexpected errors still propagate.

#### 9. Update `CovenantStore` protocol in `lib/covenants/store.py`
- **File**: `lib/covenants/store.py`
- **What**: Keep the `CovenantStore` protocol as-is (it's still the public interface). Add a docstring noting it's composed of a `CovenantRepository` + `CovenantAnchor`:
  ```python
  class CovenantStore(Protocol):
      """Interface for persisting covenant reports.
      
      Implementations typically compose a CovenantRepository (for data
      persistence) and a CovenantAnchor (for on-chain hash verification).
      See DefaultCovenantStore for the reference implementation.
      """
  ```
- **Notes**: The protocol doesn't change — `DefaultCovenantStore` satisfies it.

#### 10. Update `dependencies.py`
- **File**: `apps/rest_api/dependencies.py`
- **What**: Wire up `DefaultCovenantStore` with `SqliteCovenantRepository` + `SmartContractCovenantAnchor` (pointed at local Anvil):
  ```python
  import os
  from lib.covenants.internal.repository_sqlite import SqliteCovenantRepository
  from lib.covenants.internal.anchor_smart_contract import SmartContractCovenantAnchor
  from lib.covenants.internal.store_default import DefaultCovenantStore

  facility_provider = InMemoryFacilityProvider()
  repository = SqliteCovenantRepository(db_path="covenants.db")
  anchor = SmartContractCovenantAnchor(
      rpc_url=os.environ.get("ANVIL_RPC_URL", "http://127.0.0.1:8545"),
      private_key=os.environ.get("ANVIL_PRIVATE_KEY", "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"),
      bytecode=os.environ.get("COVENANT_ANCHOR_BYTECODE", ""),
  )
  store = DefaultCovenantStore(repository=repository, anchor=anchor)
  ```
- **Notes**: 
  - The default Anvil private key (`0xac0974...`) is Anvil's first pre-funded account.
  - `COVENANT_ANCHOR_BYTECODE` must be set (from `forge build`). If empty, the anchor will auto-deploy on first use.
  - If Anvil is not running, `SmartContractCovenantAnchor.anchor()` will raise `AnchorError`, which `DefaultCovenantStore` catches — the report is still saved to SQLite.

#### 11. Update `ComputeCovenantService`
- **File**: `apps/rest_api/covenants/compute/service.py`
- **What**: No changes needed — the service already just calls `self._store.save(report)`. The `CovenantStore` interface hasn't changed.
- **Notes**: Verify the service doesn't need to know about anchoring — it shouldn't, that's the store's job.

#### 12. Update API response serializers
- **File**: `apps/rest_api/covenants/compute/router.py` and `apps/rest_api/covenants/list/service.py`
- **What**: Add `anchorReceipt` to `_report_to_dict()`:
  ```python
  "anchorReceipt": (
      {"txHash": report.anchor_receipt.tx_hash, 
       "blockNumber": report.anchor_receipt.block_number,
       "onChainHash": report.anchor_receipt.on_chain_hash}
      if report.anchor_receipt else None
  ),
  ```
- **Notes**: Only included when the report was anchored. `None` means "not anchored on-chain".

#### 13. Add `RepositoryError` and `AnchorError` to `lib/errors.py`
- **File**: `lib/errors.py`
- **What**: Add two domain errors (no implementation details in the name):
  ```python
  class RepositoryError(FenceError):
      """Raised when a repository operation fails."""
      user_visible: bool = False
      error_code: str = "ErrorCodeRepositoryFailed"

  class AnchorError(FenceError):
      """Raised when on-chain anchoring fails."""
      user_visible: bool = False
      error_code: str = "ErrorCodeAnchorFailed"
  ```
- **Pattern**: Follow existing error hierarchy
- **Notes**: 
  - `RepositoryError` is raised by any `CovenantRepository` implementation (SQLite, Postgres, in-memory) — the name doesn't encode the storage backend.
  - `AnchorError` is raised by any `CovenantAnchor` implementation (smart contract, no-op) — the name doesn't encode "smart contract".
  - Remove `SmartContractStoreError` from `store_smart_contract.py` — replaced by `AnchorError`.

#### 14. Update tests
- **File**: `tests/lib/covenants/test_repository_inmemory.py` (new) — test `InMemoryCovenantRepository.save()`, `get_report()`, `list_reports()`.
- **File**: `tests/lib/covenants/test_repository_sqlite.py` (new) — test `SqliteCovenantRepository.save()`, `get_report()`, `list_reports()`, idempotent saves, error handling.
- **File**: `tests/lib/covenants/test_anchor_smart_contract.py` (new) — test `SmartContractCovenantAnchor.anchor()` with Anvil.
- **File**: `tests/lib/covenants/test_anchor_noop.py` (new) — test `NoOpCovenantAnchor.anchor()` returns empty receipt.
- **File**: `tests/lib/covenants/test_store_default.py` (new) — test `DefaultCovenantStore` composition: save anchors + persists, get_report delegates, list_reports delegates, anchor failure doesn't block save.

### Dependencies & Order
1. Define `AnchorReceipt` model (step 1) — needed by anchor protocol and store
2. Define `CovenantRepository` protocol (step 2) and `CovenantAnchor` protocol (step 3) — needed by implementations
3. Add `RepositoryError` and `AnchorError` (step 13) — needed by implementations
4. Rename `InMemoryCovenantStore` → `InMemoryCovenantRepository` (step 4) — implements step 2
5. Create `SqliteCovenantRepository` (step 5) — implements step 2
6. Refactor `SmartContractCovenantStore` → `SmartContractCovenantAnchor` (step 6) — implements step 3
7. Create `NoOpCovenantAnchor` (step 7) — implements step 3
8. Create `DefaultCovenantStore` (step 8) — composes steps 4/5 + 6/7
9. Update `CovenantStore` docstring (step 9) — documentation only
10. Update `dependencies.py` (step 10) — wires everything together
11. Update API serializers (step 12) — adds `anchorReceipt` to responses
12. Write tests (step 14) — after all implementations are done

### Testability Assessment
- **Unit tests**: Fully feasible. `InMemoryCovenantRepository`, `NoOpCovenantAnchor`, and `DefaultCovenantStore` are trivially testable. `SqliteCovenantRepository` can be tested with an in-memory `:memory:` database. `SmartContractCovenantAnchor` needs Anvil for integration tests.
- **Integration tests**: Feasible with Anvil. Start local chain, deploy contract, test full anchor flow. The `test_anchor_smart_contract.py` file should use Anvil's default accounts.

### Anvil Setup

Anvil (Foundry's local Ethereum sandbox) is the anchor chain:

1. **Install Foundry**: `curl -L https://foundry.paradigm.xyz | bash && foundryup`
2. **Start Anvil**: `anvil` (runs on `http://127.0.0.1:8545` with 10 pre-funded accounts)
3. **Compile the contract**: `forge build --contracts contracts/CovenantAnchor.sol`
4. **Set the bytecode env var**: `export COVENANT_ANCHOR_BYTECODE=0x...` (from `forge build` output)
5. **Start the API**: `uvicorn apps.rest_api.main:app --reload`

The `SmartContractCovenantAnchor` will auto-deploy the contract on first `anchor()` call if no `contract_address` is provided.

If Anvil is not running, `anchor()` raises `AnchorError`, which `DefaultCovenantStore` catches — the report is still saved to SQLite, just not anchored on-chain.

### Rollback
- This is a refactor that changes file names and class names. Rollback is reverting the git commit.
- The `CovenantStore` protocol interface doesn't change, so the service layer and routers are backward-compatible.
- The only API-level change is adding `anchorReceipt` to the response — this is additive, not breaking.
- SQLite database file (`covenants.db`) is created automatically on first use. To rollback, just delete the file.