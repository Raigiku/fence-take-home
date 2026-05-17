# Fence

## Reasoning and Assumptions

**In-memory persistence is intentional.** I didn't wire up a database; it's boilerplate that doesn't show any meaningful architectural decision. What matters at this stage is the contract design, domain model, and system boundaries. The smart-contract integration was included as requested.

**New facilities require code.** Each facility has its own proprietary logic that needs to map its field names and business rules to our normalized model. Right now that means writing a new Python class per facility. There's no dynamic configuration layer yet.

**Blockchain is a hash registry, not a data store.** To keep on-chain costs down, only the covenant report's hash is anchored on-chain. All parties read the full data from the web2 database; if they want to verify nothing was tampered with, they recompute the hash and compare it against what's on the blockchain. The effective interest rate was also stored on-chain as I interpreted it as a requirement.

**Database first, blockchain second.** We persist to the database (in-memory in this MVP) before submitting to the blockchain. If the on-chain call fails, the data is already saved and we can retry the anchor. The reverse order would risk losing data that was never stored locally.

**Read performance is out of scope.** No caching, indexing, or read-path optimizations in this MVP. Those concerns and more belong in the production-ready section below.

**Financial calculations use `Decimal`.** Floating-point for money is a no-go. All interest-rate and monetary computations use Python's `decimal.Decimal` to preserve precision.

## How the Design Handles Variability Across Facilities

Each facility has its own logic for core domain concepts (eligibility criteria, covenant status, effective interest rate, etc.) Instead of scattering facility-specific conditionals everywhere, I defined a common interface with these methods, and each facility is a concrete implementation that encapsulates its own rules. Adding a new facility means writing a new implementation class. Right now these are coded directly in Python, but the interface boundary means we could swap them out for a dynamic rules system later, one where business analysts design rule implementations through a frontend instead of needing a developer for every new facility.

## How the Covenant Model Influenced the Architecture

A covenant must be anchored on-chain, so the architecture depends on an external service from the get-go. That dependency means dealing with classic distributed-systems problems (transient network errors, timeouts, retries) from day one. Blockchain adds its own wrinkles: you need a funded wallet to submit transactions, and you need to monitor its balance so writes don't fail. Smart contracts are immutable once deployed, so any change means deploying a new contract entirely. Depending on the chain, that can be expensive. Contract upgrades are both an architectural and financial concern when taking this to production.

## Trade-offs Considered

| Chosen | Over | Because |
|---|---|---|
| Code-first facility definitions | Dynamic rules engine | Type safety and explicitness matter more at this stage; dynamic rules are an evolution path, not a starting point |
| Hash-only on-chain | Full data on-chain | Minimizes gas cost and avoids exposing sensitive data publicly; consumers verify integrity via hash comparison |
| Synchronous chain calls | Async event-driven | Simpler to reason about; latency coupling is acceptable at MVP scale |

## Evolving to Production-Ready

### Data & Storage

**Define production I/O boundaries.** The MVP needs clear data sources and sinks: mainly a database for persistence and the blockchain for anchoring. On the blockchain side, the Blockchain Trilemma means decentralization, security, and scalability involve trade-offs; not every chain fits every use case. More data on-chain means more gas cost, and on-chain data is public by default, so sensitive info needs encryption before it hits the ledger. If on-chain storage is too expensive, IPFS can work as decentralized file storage: store the hash on-chain, the encrypted payload off-chain. If public visibility is itself a concern, private blockchains are worth exploring.

**Blockchain cost observability.** On-chain operations cost gas. Track and surface per-operation costs so we can optimize contract calls and catch cost anomalies early.

**Denormalized read views.** The codebase uses an append-only model: covenant reports are created, never mutated. That keeps the write path simple, but read queries that need the latest state or aggregations will have to scan or compute on the fly. Denormalized views (materialized or projected) built from the append-only log can serve common read patterns without sacrificing the write model's simplicity, but only if read demand justifies the added complexity.

### Caching Strategy

**Cache by mutation frequency.** Anything that doesn't change often can be cached: facility configs, eligibility rules, covenant thresholds, even secrets fetched from the secrets manager. The key question is how stale a cached value can be before it causes problems. Entities that rarely mutate can be cached aggressively with long TTLs; within a single entity, attributes that change less frequently can be cached independently of the ones that change often. The goal is to avoid hitting the database or recomputing expensive values on every request when the underlying data hasn't moved.

### Observability & Operations

**Measure before scaling.** Review infrastructure sizing against current and near-term demand. Premature over-provisioning is wasteful; under-provisioning is risky. Instrument first, then scale based on data.

**Add observability.** Structured logs and distributed traces are non-negotiable. Grafana is a solid ecosystem choice: dashboards, log aggregation, and alerting in one stack.

**Real-time alerting.** Surface errors and performance degradation right away. Grafana Alertmanager (or similar) can integrate with Slack/PagerDuty so the right people react fast.

### Reliability

**Idempotent covenant creation.** Guard against duplicate `POST` requests from API consumers.

**Retry and self-healing for external writes.** Both database and blockchain writes can fail transiently. Exponential backoff and scheduled or reactive self-healing will help.

**Async processing if blockchain latency hurts.** If on-chain transaction confirmation times become a bottleneck, shift to an event-driven model: acknowledge the request immediately, process the anchor asynchronously, and notify the consumer on completion.

**Max request size limits.** Set an upper bound on request body size to prevent oversized payloads from consuming resources or being used as a denial-of-service vector.

**Stricter request payload validation.** The current validation covers the basics, but production needs deeper checks (field types, value ranges, string lengths, structural constraints) to reject malformed input early and avoid propagating garbage through the pipeline.

**Health check endpoint.** Add a `/health` endpoint that confirms the API, database, and blockchain node are reachable. Load balancers and orchestrators need this to route traffic away from unhealthy instances.

### Architecture

**Dynamic rules for business analysts.** Hard-coding eligibility criteria and effective-interest-rate logic per facility could become a bottleneck. Options range from lightweight (a library that evaluates Excel-like formulas, or Google Sheets templates read at runtime) to heavy (an in-house rules engine or a SaaS product). The right choice depends on how often new facilities onboard and how complex their rules are. Measure the current cycle time before investing. If a third party is considered, review data-privacy implications carefully since financial data is involved. A middle ground worth exploring: using LLMs to generate rule implementations from natural-language descriptions: the analyst describes the logic, the LLM produces the code, and the analyst verifies correctness through test cases rather than reading code directly.

**Decouple covenant and facility domains.** The current `lib` package has some conceptual overlap between covenants and facilities. A small redesign (introducing an intermediary module or duplicating subset DTOs) would let each domain evolve independently without dragging the other along.

### Security

**Authentication and authorization.** The API currently has no access control. Before production, add an auth mechanism (API keys or OAuth2 depending on the consumer profile) so only authorized parties can submit or retrieve covenant data.

**Security infrastructure.** Beyond auth, sort out the standard concerns: rate limiting to protect against abuse, DDoS mitigation (cloud-provider WAFs or services like Cloudflare), and bot detection. On the network side, put internal services behind a private network (VPN, IP whitelisting, or a VPC) so databases and other infrastructure aren't publicly reachable.

**Smart contract access control.** The CovenantAnchor contract currently allows anyone to publish a covenant. Before production, add role-based or origin-based restrictions so only authorized addresses can call the write functions. Otherwise anyone who finds the contract can anchor arbitrary data.

**Secrets management.** No secrets should live in environment files or source code. Use a secrets manager (HashiCorp Vault, AWS Secrets Manager, or similar) to store private keys, API tokens, database credentials, and any other sensitive config. This also enables rotation without redeploying.

**Dependency security monitoring.** With the current AI landscape, vulnerabilities in open-source dependencies are popping up faster than ever. Active monitoring (automated CVE scanning, Dependabot-style alerts, a defined patch SLA) is a must. A dependency that was safe last week may not be safe this week, and the cadence is only increasing.


## Setup and usage instructions


### Prerequisites

Install the required CLI tools if you don't have them already:

**Docker** (runs the local Anvil blockchain)

```bash
# macOS (Homebrew)
brew install --cask docker

# Or download from https://www.docker.com/products/docker-desktop
```

**Foundry** (Solidity compiler & deploy tools — provides `forge`)

```bash
curl -L https://foundry.paradigm.xyz | bash
foundryup
```

**Python 3.11+** (API server & tests)

```bash
# macOS (Homebrew)
brew install python@3.11

# Or download from https://www.python.org/downloads/
```

Verify everything is installed:

```bash
docker --version
forge --version
python3 --version
```

---

### 1. Start the local blockchain (Anvil)

```bash
docker compose up -d
```

### 2. Deploy the CovenantAnchor contract

```bash
cd contracts
forge install
forge create --rpc-url http://127.0.0.1:8545 --private-key 0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80 src/CovenantAnchor.sol:CovenantAnchor --broadcast
```

Note the `deployedTo` address from the output — you'll need it below.

### 3. Configure environment variables

```bash
cd backend
cp .env.example .env
```

Then edit `backend/.env` and set `COVENANT_ANCHOR_CONTRACT_ADDRESS` to the address from step 2.

### 4. Install Python dependencies

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 5. Start the API server

```bash
cd backend
source .venv/bin/activate
uvicorn main:app --app-dir apps/rest_api --reload
```

The API will be available at `http://127.0.0.1:8000`.

### 6. Run the unit tests

No running services required — unit tests are self-contained.

```bash
cd backend
source .venv/bin/activate
pytest tests/lib -v
```

### 7. Run the Solidity tests

```bash
cd contracts
forge test -vv
```

### 8. Run the integration tests

Requires Anvil running and the contract deployed (steps 1–2).

```bash
cd backend
source .venv/bin/activate
pytest tests/integration -v
```

### 9. Example API requests

**Create a covenant** (`POST /v1/covenants`):

```bash
curl --request POST \
  --url http://127.0.0.1:8000/v1/covenants \
  --header 'content-type: application/json' \
  --data '{
  "facility_id": "facility-a",
  "assets": [
    {
      "external_id": "EDU-STU-10001",
      "effective_date": "2024-06-25",
      "reporting_date": "2026-01-15",
      "status": "open",
      "is_eligible": true,
      "student_id": "STU-10001",
      "school_id": "SCH-001",
      "loan_status": "current",
      "disbursement_amount": 6500,
      "outstanding_amount": 4875,
      "repaid_amount": 1625,
      "interest_rate_percentage": 20.86,
      "days_past_due": 0,
      "country": "ES",
      "amount": 6500
    },
    {
      "external_id": "EDU-STU-10002",
      "effective_date": "2024-08-15",
      "reporting_date": "2026-01-15",
      "status": "open",
      "is_eligible": true,
      "student_id": "STU-10002",
      "school_id": "SCH-002",
      "loan_status": "current",
      "disbursement_amount": 12000,
      "outstanding_amount": 10200,
      "repaid_amount": 1800,
      "interest_rate_percentage": 18.54,
      "days_past_due": 0,
      "country": "ES",
      "amount": 12000
    }
  ]
}'
```

**List covenants** (`GET /v1/covenants`):

```bash
curl --request GET \
  --url http://127.0.0.1:8000/v1/covenants
```