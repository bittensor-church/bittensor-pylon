# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Bittensor Pylon is a high-performance, asynchronous proxy for a Bittensor subnet. It is organized as a **monorepo** with three independent packages:

| Package | PyPI Name | Description |
|---------|-----------|-------------|
| `pylon_commons` | - | Shared types, models, and utilities (vendored into client at build time) |
| `pylon_client` | `bittensor-pylon-client` | Lightweight Python client library for the Pylon service API |
| `pylon_service` | - | Core REST API service that connects to Bittensor network (distributed as Docker image) |

When working on a particular package, you must read it's README.md, if it exists.

### Dependency Structure
```
pylon_commons (no dependencies on other packages)
    ↑
    ├── pylon_client (depends on pylon_commons)
    └── pylon_service (depends on pylon_commons)
```

## Development Commands

### Package Management
- Uses `uv` as the package manager (faster than pip)
- Each package has its own `pyproject.toml` and `noxfile.py`
- Install dependencies for a specific package: `cd pylon_service && uv sync --group dev`
- Build a specific package: `cd pylon_client && uv build`

### Running Python Commands
- Run python command: `uv run python`

### Testing
- Run all pact tests: `nox -s test-pact`
- Run tests for a specific package: `cd pylon_service && nox -s test`
- Run specific test: `cd pylon_service && nox -s test -- -k "test_name"`

IMPORTANT: In pylon_client and pylon_commons, run `nox -s test-3.14`, as running only `test` will run tests on multiple
python versions and take much time.

### Code Quality
- Format and lint all packages: `nox -s format`
- Format a specific package: `cd pylon_client && nox -s format`
- Uses `ruff` for formatting and linting, `pyright` for type checking
- Line length: 120 characters

### Running the Service
- Local development: `cd pylon_service && uvicorn pylon_service.main:app --host 0.0.0.0 --port 8000`
- Docker: Build from repository root with `docker build -f pylon_service/Dockerfile .`

## Architecture

The application follows a clear separation of concerns with these core components:

### pylon_commons Package
Shared utilities and models used by both client and service:
- **`pylon_commons/models.py`**: Bittensor-specific models (Block, Neuron, Certificate, SubnetHyperparams, etc.)
- **`pylon_commons/endpoints.py`**: Endpoint path definitions using the `Endpoint` enum
- **`pylon_commons/settings.py`**: Manages application configuration using `pydantic-settings`, loading from a `.env` file
- **`pylon_commons/requests.py`**: Pydantic request models for API validation
- **`pylon_commons/responses.py`**: Pydantic response models for API serialization
- **`pylon_commons/types.py`**: Type definitions and NewType wrappers

### pylon_service Package
The REST API service, organized with an `api/` package containing versioned subpackages (`v1/`, `_unstable/`) and shared infrastructure at root:
- **`pylon_service/main.py`**: The main entry point. It wires up the application, manages the startup/shutdown lifecycle
- **`pylon_service/dependencies.py`**: DI providers shared across all API versions
- **`pylon_service/identities.py`**: Identity system for multi-subnet/multi-wallet support with per-identity authentication
- **`pylon_service/bittensor/client.py`**: Manages all interactions with the Bittensor network using the `turbobt` library, including wallet operations. Provides `AbstractBittensorClient` base class and `TurboBtClient` implementation
- **`pylon_service/bittensor/pool.py`**: Manages `BittensorContactPool` for acquiring and sharing `BittensorContactRouter` instances per wallet
- **`pylon_service/api/utils.py`**: Shared `handler()` decorator used by all API versions to create Litestar handlers from `Endpoint` enums
- **`pylon_service/api/v1/api.py`**: The v1 Litestar-based API layer that defines all v1 endpoints using two controllers:
  - `OpenAccessController`: Endpoints under `/subnet/{netuid}/` (requires `open_access_token`)
  - `IdentityController`: Endpoints under `/identity/{identity_name}/subnet/{netuid}` (requires per-identity token)
- **`pylon_service/api/v1/routers.py`**: v1 router registration
- **`pylon_service/api/v1/tasks.py`**: Contains `ApplyWeights` and `SetCommitment` background tasks for v1 API
- **`pylon_service/api/v1/utils.py`**: Epoch and commit window calculation utilities for v1 weight management
- **`pylon_service/api/_unstable/api.py`**: Unstable/experimental API endpoints
- **`pylon_service/api/_unstable/routers.py`**: Unstable router registration

### pylon_client Package
The client library:
- **`pylon_client/_internal/sync/`**: Synchronous client implementation
  - `PylonClient`: Main synchronous client class
  - `OpenAccessApi`: Methods for open access endpoints
  - `IdentityApi`: Methods for identity-scoped endpoints
  - `HttpCommunicator`: HTTP client for making requests
- **`pylon_client/_internal/asynchronous/`**: Asynchronous client implementation
  - `AsyncPylonClient`: Main asynchronous client class
  - `AsyncOpenAccessApi`: Async methods for open access endpoints
  - `AsyncIdentityApi`: Async methods for identity-scoped endpoints
  - `AsyncHttpCommunicator`: Async HTTP client for making requests

Both clients follow the Communicator pattern, allowing for different transport implementations (HTTP for production, mock for testing).

### Key Dependencies
- **Web Framework**: Litestar (not FastAPI)
- **Bittensor**: `turbobt` library for blockchain interaction, `bittensor.wallet` for wallet operations
- **Config**: `pydantic-settings` with `.env` file support
- **HTTP Client**: `httpx` for async HTTP requests
- **Containerization**: Docker

### Background Tasks
- **`ApplyWeights`** (`pylon_service/api/v1/tasks.py`): Applies weights to the subnet on-demand (triggered by PUT /subnet/weights endpoint)
  - Uses retry logic with exponential backoff (configurable: default 200 attempts, 1-second delay)
  - Handles both commit-reveal and direct weight setting based on subnet hyperparameters

## API Endpoints

All endpoints are prefixed with `/api/v1`. The API supports two access patterns:

### Access Patterns

1. **Open Access** (`/api/v1/subnet/{netuid}/...`): Read-only endpoints requiring `open_access_token` authentication
2. **Identity Access** (`/api/v1/identity/{identity_name}/subnet/{netuid}/...`): Full access requiring per-identity token authentication

### Authentication & Identities

The service supports multi-subnet/multi-wallet operations through an identity system (`pylon_service/identities.py`):
- Each identity has its own wallet (coldkey/hotkey pair), subnet, and authentication token
- Identities are configured via environment variables: `PYLON_ID_{IDENTITY_NAME}_*`
- Required per-identity settings: `wallet_name`, `hotkey_name`, `netuid`, `token`
- List of active identities: `PYLON_IDENTITIES` (comma-separated)
- Example: For identity "sn1", set `PYLON_ID_SN1_WALLET_NAME`, `PYLON_ID_SN1_HOTKEY_NAME`, `PYLON_ID_SN1_NETUID`, `PYLON_ID_SN1_TOKEN`

### Endpoint List

#### Authentication
- **POST `/api/v1/login/identity/{identity_name}`**: Login with identity credentials
  - Returns: `{"netuid": 1, "identity_name": "sn1"}`

#### Neuron Data (Open Access & Identity)
- **GET `/api/v1/subnet/{netuid}/block/{block_number}/neurons`**: Get neurons at specific block
- **GET `/api/v1/subnet/{netuid}/block/latest/neurons`**: Get neurons at latest block
- **GET `/api/v1/subnet/{netuid}/block/recent/neurons`**: Get cached neurons (fast, may be slightly behind latest)
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/{block_number}/neurons`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/neurons`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/recent/neurons`**: Identity version
- The at-block and latest neuron endpoints accept an optional `?mechanism_id=<n>` query parameter (default 0). Only `incentive` and `last_update` are per mechanism; other fields are subnet-wide. The response carries `mechanism_id`. Recent (cached) neurons and validators are always mechanism 0. A mechanism the subnet does not have returns 404.

#### Validators (Open Access & Identity)
- **GET `/api/v1/subnet/{netuid}/block/{block_number}/validators`**: Get validators at specific block
- **GET `/api/v1/subnet/{netuid}/block/latest/validators`**: Get validators at latest block
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/{block_number}/validators`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/validators`**: Identity version

#### Certificates (Open Access & Identity)
- **GET `/api/v1/subnet/{netuid}/block/latest/certificates`**: Get all certificates for the subnet
- **GET `/api/v1/subnet/{netuid}/block/latest/certificates/{hotkey}`**: Get certificate for specific hotkey
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/certificates`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/certificates/{hotkey}`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/certificates/self`**: Get certificate for identity's wallet
- **POST `/api/v1/identity/{identity_name}/subnet/{netuid}/certificates/self`**: Generate certificate keypair for identity's wallet
  - Request body: `{"algorithm": 1}` (1 = ED25519, currently the only supported algorithm)

#### Commitments (Open Access & Identity)
- **GET `/api/v1/subnet/{netuid}/block/latest/commitments`**: Get all commitments for the subnet
- **GET `/api/v1/subnet/{netuid}/block/latest/commitments/{hotkey}`**: Get commitment for specific hotkey
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/commitments`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/commitments/{hotkey}`**: Identity version
- **GET `/api/v1/identity/{identity_name}/subnet/{netuid}/block/latest/commitments/self`**: Get commitment for identity's wallet
- **POST `/api/v1/identity/{identity_name}/subnet/{netuid}/commitments`**: Set commitment on-chain for identity's wallet

#### Subnet Epoch (Unstable API only, Open Access & Identity)
- **GET `/api/_unstable/openaccess/subnet/{netuid}/block/latest/epoch`**: Get the subnet's epoch state at latest block
- **GET `/api/_unstable/openaccess/subnet/{netuid}/block/{block_number}/epoch`**: Get the subnet's epoch state at specific block
- **GET `/api/_unstable/identity/{identity_name}/subnet/{netuid}/block/latest/epoch`**: Identity version
- **GET `/api/_unstable/identity/{identity_name}/subnet/{netuid}/block/{block_number}/epoch`**: Identity version
- Returns `{"block": {...}, "netuid": 1, "tempo": 360, "last_epoch_block": 9848975}`, read from `SubtensorModule.Tempo` and `SubtensorModule.LastEpochBlock` at the block. `last_epoch_block` is the block of the subnet's last epoch attempt, so the next automatic epoch is due at `last_epoch_block + tempo`; it also moves without an epoch running when the tempo is changed or a slot is skipped. A block from before the runtime that stores `LastEpochBlock` returns 501. A subnet that does not exist at the block returns 404. Pylon's own epoch arithmetic (weights, commit windows) does not use it.

#### Weight Management (Identity Only)
- **PUT `/api/v1/identity/{identity_name}/subnet/{netuid}/weights`**: Set weights for the subnet (triggers background ApplyWeights task)
  - Request body: `{"weights": {"hotkey1": 0.5, "hotkey2": 0.3, ...}}`
  - Automatically handles commit-reveal or direct weight setting based on subnet configuration


## turbobt Integration

`turbobt` is a Python library providing core functionalities for interacting with the Bittensor blockchain. The application uses it through the `TurboBtClient` implementation in `pylon_service/bittensor/client.py`:

### Client Architecture
- **`AbstractBittensorClient`**: Abstract base class defining the interface for Bittensor operations
- **`TurboBtClient`**: Production implementation using the turbobt library
- **`BittensorContactPool`**: Connection pool that maintains one `BittensorContactRouter` instance per wallet, managed via `BittensorContactPool.acquire(wallet)` context manager

### Key turbobt Features Used
- **Blockchain Interaction**:
  - `Bittensor.head.get()`: Fetches the latest block from the blockchain
  - `Bittensor.block(block).get()`: Retrieves a specific block by its number
  - `Bittensor.subnet(netuid)`: Accesses a specific subnet
    - `Subnet.list_neurons(block_hash)`: Lists all neurons within a subnet for a given block
    - `Subnet.get_hyperparameters()`: Fetches the hyperparameters for a subnet
    - `Subnet.get_certificates()`: Fetches all certificates for a subnet
    - `Subnet.generate_certificate_keypair()`: Generates a new certificate keypair
- **Wallet Integration**: Using a `bittensor.wallet.Wallet` instance: `Bittensor(wallet=...)`
- **Weight Operations**: On-chain weight setting and commit-reveal weights
- **Asynchronous Design**: All network and blockchain operations within `turbobt` are inherently asynchronous

## Configuration

Configuration is managed in `pylon_commons/settings.py` using `pydantic-settings`. Environment variables are loaded from a `.env` file (template at `pylon_service/envs/test_env.template`).

All settings use the `PYLON_` prefix. Example: `PYLON_BITTENSOR_NETWORK=finney`

### Core Settings
- **Bittensor networks**:
  - `bittensor_network`: Main network URI (default: "finney")
  - `bittensor_archive_network`: Archive network URI for historical data (default: "archive")
  - `bittensor_archive_blocks_cutoff`: Block number threshold for switching to archive network (default: 300)
  - `bittensor_wallet_path`: Path to wallet directory (required)

- **Access Control**:
  - `identities`: List of identity names for multi-subnet support (e.g., `["sn1", "sn2"]`)
  - `open_access_token`: Token for open access endpoints
  - `metrics_token`: Token for metrics endpoint access

- **Subnet Configuration**:
  - `tempo`: Subnet epoch length in blocks (default: 360)
  - `commit_cycle_length`: Number of tempos between weight commitments (default: 3)
  - `commit_window_start_offset`: Offset from interval start to begin commit window (default: 180)
  - `commit_window_end_buffer`: Buffer at end of commit window before interval ends (default: 10)

- **Weight Submission**:
  - `weights_retry_attempts`: Max retry attempts for weight submission (default: 200)
  - `weights_retry_delay_seconds`: Delay between retries (default: 1)

- **Commitment Submission**:
  - `commitment_retry_attempts`: Max retry attempts for commitment submission (default: 10)
  - `commitment_retry_delay_seconds`: Delay between retries (default: 1)

- **Recent Objects Caching** (in `pylon_service/settings.py`):
  - `recent_objects_soft_limit_blocks`: Soft age limit in blocks; emits warning if data is older (default: 100)
  - `recent_objects_hard_limit_blocks`: Hard age limit; returns error if data is older (default: 150)
  - `recent_objects_refresh_lead_blocks`: Blocks before soft limit to trigger cache refresh (default: 10)
  - `recent_objects_netuids`: List of additional subnet UIDs to cache (default: [])
  - By default, data is cached for all subnets configured in identities

- **Monitoring**:
  - `environment` (in `pylon_commons/settings.py`, env `PYLON_ENVIRONMENT`): Deployment environment name; single source of truth for both Sentry and OTEL (default: "production")
  - Sentry (`SentrySettings` in `pylon_service/settings.py`, env prefix `PYLON_SENTRY_`):
    - `dsn` (`PYLON_SENTRY_DSN`): Sentry DSN for error tracking; empty disables Sentry (default: "")
    - `environment` (`PYLON_SENTRY_ENVIRONMENT`): Sentry environment name; falls back to `PYLON_ENVIRONMENT` when left unset
  - OpenTelemetry traces (`OtelSettings` in `pylon_service/settings.py`, env prefix `PYLON_OTEL_`):
    - `collector_endpoint` (`PYLON_OTEL_COLLECTOR_ENDPOINT`): Base URL of an OTLP collector; empty disables traces (default: "")
    - `deployment_environment` (`PYLON_OTEL_DEPLOYMENT_ENVIRONMENT`): OTEL `deployment.environment.name` attribute; falls back to `PYLON_ENVIRONMENT` when left unset
    - `service_version` (`PYLON_OTEL_SERVICE_VERSION`): OTEL `service.version` attribute; injected automatically at Docker build time (default: "")

- **Development**:
  - `docker_image_name`: Docker image name (default: "bittensor_pylon")
  - `debug`: Enable debug mode (default: false)

### Identity Configuration

Per-identity settings use the pattern `PYLON_ID_{IDENTITY_NAME}_*` (uppercase):
- `PYLON_ID_{NAME}_WALLET_NAME`: Wallet name (coldkey)
- `PYLON_ID_{NAME}_HOTKEY_NAME`: Hotkey name
- `PYLON_ID_{NAME}_NETUID`: Subnet UID
- `PYLON_ID_{NAME}_TOKEN`: Authentication token for this identity

Example for identity "sn1":
```bash
PYLON_ID_SN1_WALLET_NAME=my_wallet
PYLON_ID_SN1_HOTKEY_NAME=my_hotkey
PYLON_ID_SN1_NETUID=1
PYLON_ID_SN1_TOKEN=secret_token_here
```

## Testing Notes

- Uses `pytest` with `pytest-asyncio` for async test support
- Test environment for service: Set `PYLON_ENV_FILE=tests/.test-env` (nox does this automatically)
- Both sync (`PylonClient`) and async (`AsyncPylonClient`) clients exist and support testing mode

### Client Test Import Policy

Client tests (`pylon_client/tests/`) MUST default to testing the `unstable` API (`pylon_client.artanis.unstable`, `client.unstable.*`).
V1 API (`pylon_client.artanis.v1`, `client.v1.*`) should only have separate tests where it differs from unstable (currently: `GetCommitmentsResponse`).

**Exception:** Test infrastructure CAN use `_internal` imports:
- `Endpoint` enums from `pylon_client._internal.pylon_commons.{endpoints,_unstable.endpoints,v1.endpoints}`
- Request classes from `pylon_client._internal.pylon_commons.{_unstable,v1}.requests`
- `TIMEOUT_HEADER` from `pylon_client._internal.pylon_commons.timeout`
- `IdentityLoginResponse` from `pylon_client._internal.pylon_commons._unstable.responses`

### Service API Testing

The service endpoints are tested using `MockBittensorClient` (`pylon_service/tests/mock_bittensor_client.py`), which provides a mock implementation of `AbstractBittensorClient` for testing without blockchain interactions.

#### MockBittensorClient Features
- **All methods are async**: Including `mock_behavior()` context manager and `reset_call_tracking()`
- **Async Behavior Queue System**: Configure method behaviors using async context manager
  ```python
  async with mock_client.mock_behavior(
      get_latest_block=[Block(number=100, hash=BlockHash("0x123"))],
      _get_certificates=[{hotkey: certificate}],
  ):
      # Test code here
  ```
- **Call Tracking**: All method calls are tracked in `mock_client.calls` dict (using `defaultdict(list)`):
  ```python
  # Check entire call arguments in one assert
  assert mock_client.calls["commit_weights"] == [
      (settings.bittensor_netuid, weights),
  ]
  ```
- **Flexible Behaviors**: Each behavior can be:
  - A value to return directly
  - A callable that receives method arguments
  - An exception instance to raise

#### Test Structure
- **One file per endpoint**: Each endpoint has its own test file (e.g., `test_put_weights_endpoint.py`)
- **Test organization**: Tests are organized in subdirectories:
  - `pylon_service/tests/open_access_endpoints/`: Tests for open access endpoints
  - `pylon_service/tests/identity_endpoints/`: Tests for identity-scoped endpoints
- **Shared fixtures**: Common fixtures in `pylon_service/tests/conftest.py`:
  - `mock_bt_contact_pool`: Shared `BittensorContactPool` with `MockBittensorContact` instances (session-scoped)
  - `open_access_mock_bt_client`: Mock client for open access endpoints (no wallet)
  - `sn1_mock_bt_client`: Mock client for "sn1" identity (with wallet)
  - `sn2_mock_bt_client`: Mock client for "sn2" identity (with wallet)
  - `test_app`: Returns configured Litestar app with mocked client pool (session-scoped)
  - `test_client`: Returns `AsyncTestClient` (session-scoped async fixture using `@pytest_asyncio.fixture`)
- **Test helpers** (`pylon_service/tests/helpers.py`):
  - `wait_for_background_tasks(tasks_to_wait: Iterable[asyncio.Task], timeout: float)`: Wait for specific background tasks to complete
    - Takes actual task objects (e.g., `ApplyWeights.tasks_running`), not task names
    - Uses `asyncio.wait()` for native async task synchronization
    - Example: `await wait_for_background_tasks(ApplyWeights.tasks_running)`
  - `wait_until(func: Callable, timeout: float, sleep_interval: float)`: Wait until a condition becomes true
- **Comprehensive coverage**: Tests cover success cases, error cases, and validation errors

#### Testing Best Practices (REMEMBER FOR ETERNITY)

1. **Response Validation**: ALWAYS check the whole `response.json()` in one assert comparing a complete dict
   ```python
   # ✅ CORRECT
   assert response.json() == {
       "detail": "weights update scheduled",
       "count": 3,
   }

   # ❌ WRONG - multiple asserts
   assert response.json()["detail"] == "weights update scheduled"
   assert response.json()["count"] == 3
   ```

2. **Parametrized Tests**: Use `pytest.mark.parametrize` with `pytest.param` and snake_case IDs
   ```python
   @pytest.mark.parametrize(
       "algorithm",
       [
           pytest.param(0, id="algorithm_zero"),
           pytest.param(2, id="algorithm_two"),
           pytest.param("invalid", id="invalid_type"),
       ],
   )
   ```

3. **URL Hardcoding**: Hard code URLs in tests (don't use constants or variables)
   ```python
   # ✅ CORRECT
   response = await client.get("/api/v1/certificates/self")

   # ❌ WRONG
   response = await client.get(f"{API_PREFIX}/certificates/self")
   ```

4. **Docstring Style**: ALWAYS break line after `"""` even for one-line docstrings
   ```python
   # ✅ CORRECT
   def test_example():
       """
       Test that example works correctly.
       """
       pass

   # ❌ WRONG
   def test_example():
       """Test that example works correctly."""
       pass
   ```

5. **Background Task Synchronization**: Use `wait_for_background_tasks()` helper instead of `asyncio.sleep()`
   ```python
   # ✅ CORRECT - wait for specific tasks (pass the task set/list)
   await wait_for_background_tasks(ApplyWeights.tasks_running)

   # ❌ WRONG - unreliable timing
   await asyncio.sleep(0.5)
   ```

6. **Mock Behavior Setup**: Account for ALL method calls including those from background tasks
   ```python
   # Background tasks may call get_latest_block multiple times
   async with mock_client.mock_behavior(
       get_latest_block=[
           Block(number=1000, hash=BlockHash("0xabc123")),  # First call
           Block(number=1001, hash=BlockHash("0xabc124")),  # Second call from background task
       ],
   ):
   ```

7. **Call Tracking Validation**: Check entire call arguments in one assert (like response.json())
   ```python
   # ✅ CORRECT - check entire call tuple
   assert mock_client.calls["commit_weights"] == [
       (settings.bittensor_netuid, weights),
   ]

   # ❌ WRONG - separate asserts
   assert len(mock_client.calls["commit_weights"]) == 1
   assert mock_client.calls["commit_weights"][0][0] == settings.bittensor_netuid
   ```

## Integration Testing

Integration tests live in `pylon_service/tests/integration/` and test against a real Bittensor local chain running in Docker.

**Before working on integration tests, read [`pylon_service/tests/integration/localchain/README.md`](pylon_service/tests/integration/localchain/README.md)** — it describes the localchain setup, seeded data, and important particularities (e.g., the drand workaround).

### Localchain (Docker Container)

Tests use `localchain` — a Docker container running a local Bittensor blockchain (`ghcr.io/opentensor/subtensor-localnet:main`) with fast block times for quick testing. Before running tests, a snapshot image must be prepared:

```bash
# Build the prepared snapshot image (from repo root):
nox -s prepare-localchain

# Or from pylon_service:
cd pylon_service && nox -s prepare-localchain
```

This runs `tests/integration/localchain/prepare_chain.py`, which:
1. Starts a fresh container from the base subtensor image
2. Seeds it with test data (transfers TAO, creates subnets 1 & 2, registers 256 neurons per subnet, stakes, sets commitments)
3. Commits the container state as Docker image `prepared-localnet:latest`

### Running Integration Tests

```bash
# From repo root:
nox -s test-integration

# From pylon_service:
cd pylon_service && nox -s test-integration

# Run specific test:
cd pylon_service && nox -s test-integration -- -k "test_name"
```

The `test-integration` nox session runs pytest with `PYLON_ENV_FILE=tests/.test-env` against `tests/integration/`.

### Test Categories

Integration tests are divided into distinct categories:

#### 1. Client-Service E2E (`tests/integration/client_service_e2e/`)
Full end-to-end flow tests: **PylonClient → Litestar pylon_service (in-process) → localchain**.
- Pytest fixtures start a localchain container and a real Uvicorn server (in a daemon thread) per test package
- A real `PylonClient` connects to that server
- **Purpose**: Verify that flows work correctly and edge cases are handled — NOT to check exact data values from the chain
- Key fixtures: `localchain` (package-scoped), `pylon_service` (package-scoped), `pylon_client` (package-scoped)

#### 2. Contact Tests (`tests/integration/contact/`)
Direct tests of Bittensor contacts (turbobt) against localchain, without the pylon service layer.
- Read tests use the prepared snapshot (`prepared-localnet:latest`)
- Write tests use a fresh unprepared chain
- Key fixtures: `read_chain` (module-scoped), `write_chain` (module-scoped), `open_contact`, `wallet_contact`

#### 3. Contact Resilience Tests (`tests/integration/contact_resilience/`)
Chaos/fault-injection tests using toxiproxy to simulate network failures between contacts and the chain.

### Key Infrastructure

| Component | Location | Description |
|-----------|----------|-------------|
| `LocalChainManager` | `tests/integration/localchain/manager.py` | Manages Docker containers (start, stop, snapshot) |
| `DevAccount` enum | `tests/integration/localchain/dev_accounts.py` | Pre-seeded dev accounts: alice, bob, charlie, dave |
| `UvicornServer` | `tests/helpers.py` | Runs Litestar app in a daemon thread for e2e tests |
| Snapshot script | `tests/integration/localchain/prepare_chain.py` | Seeds chain data and creates Docker snapshot |

### CRITICAL: Test Isolation Rules

**This is the most important rule for integration tests and MUST be followed without exception.**

Tests share a single localchain container (per package/module scope) for performance. Because the chain is stateful, **every test MUST ensure it does not corrupt state for other tests**. The order of test execution MUST NOT affect test results.

Concrete rules:
1. **Read-only tests** need no special handling — they don't modify chain state
2. **State-modifying tests** MUST do one of:
   - **Restore state after the test**: Undo any chain mutations in teardown (e.g., reset weights, remove commitments)
   - **Be self-sufficient**: Set up all required state at the beginning of the test, not relying on state left by other tests
   - **Use unique resources**: Operate on unique netuids, hotkeys, or other identifiers that no other test touches
3. **Never assume test execution order** — tests must pass regardless of whether they run first, last, or in isolation
4. **Never leave "poison" state** — if a test sets weights, registers a neuron, or modifies hyperparameters, it must ensure this won't break unrelated tests that read from the same subnet

When writing a new integration test that modifies state, always ask: "If another test reads the chain after mine, will it still get the data it expects?"

### Spec vs Reality Mismatch (xfail rule)

When a test fails because the **test specification differs from actual service/client behavior** (not because of a bug in the test itself), do NOT modify the application code to match the spec. Instead:
1. Mark the test with `@pytest.mark.xfail(reason="<clear description of the mismatch>")` 
2. Keep the test implementation as-is, reflecting the original specification
3. Report all such cases in a summary after implementation is complete

## Development Workflow

1. Create `.env` from template: `cp pylon_service/envs/test_env.template .env`
2. Install dependencies: `cd pylon_service && uv sync --group dev`
3. Run tests: `nox -s test` (from root) or `cd pylon_service && nox -s test`
4. Format code: `nox -s format`
5. Run service: `cd pylon_service && uvicorn pylon_service.main:app --reload --host 127.0.0.1 --port 8000`

### Release Process

The project has two independent products with separate release workflows. Releases are managed by `release-toolkit`,
which computes the version bump from commits matching each package's `impacts` filter, updates `CHANGELOG.md`, creates
a bump commit, and pushes the annotated release tag. Versions are determined from git tags using `hatch-vcs` - there are
no version files in the code.

#### Client Release (PyPI)

The client library is published to PyPI when a `client-v*` tag is pushed:

```bash
cd pylon_client && rt release
```

This runs `rt release`, which creates the changelog bump commit and pushes the `client-v<version>` tag, triggering the
release workflow to publish to PyPI.

#### Service Release (Docker Hub)

The service is published to Docker Hub when a `service-v*` tag is pushed:

```bash
cd pylon_service && rt release
```

This runs `rt release`, which creates the changelog bump commit and pushes the `service-v<version>` tag, triggering the
release workflow to publish to Docker Hub.

#### Version Management

| Product | Tag Pattern | Published To |
|---------|-------------|--------------|
| Client | `client-v<semver>` | PyPI (`bittensor-pylon-client`) |
| Service | `service-v<semver>` | Docker Hub (`backenddevelopersltd/bittensor-pylon`) |

**How it works**: Version is extracted from git tags at build time using `hatch-vcs`. Local builds without matching tags use fallback version `0.0.0`.

## Common Gotchas and Important Notes

### Monorepo Structure
- **Three packages**: `pylon_commons`, `pylon_client`, `pylon_service`
- **pylon_commons vendoring**: Vendored into `pylon_client` via symlink at `pylon_client/_internal/pylon_commons` pointing to `../../../pylon_commons/pylon_commons`
- **Service**: Uses `pylon_commons` via editable install (`uv.sources` in `pyproject.toml`)
- **CI/CD**: Root `noxfile.py` orchestrates all packages; individual `noxfile.py` files handle package-specific tasks

### Package Distribution
- **Commons**: Not published separately - vendored into client, used by service via editable install
- **Client**: Published as `bittensor-pylon-client` to PyPI (includes vendored `pylon_commons`)
- **Service**: Published as Docker image to Docker Hub (not distributed via PyPI)

### Testing
- **Session-scoped fixtures**: Many test fixtures (`test_app`, `test_client`, `mock_bt_contact_pool`) are session-scoped for performance
- **Contact pool sharing**: All tests in a session share the same `BittensorContactPool`, but each test gets fresh mock contacts via `reset_call_tracking()`
- **Background tasks**: Always use `wait_for_background_tasks()` instead of `asyncio.sleep()` for reliability

### API Access Patterns
- **Open Access**: Read-only, requires `open_access_token`, uses `/api/v1/subnet/{netuid}/...` paths
- **Identity Access**: Full access including writes, requires per-identity token, uses `/api/v1/identity/{name}/subnet/{netuid}/...` paths
- **No mixing**: An identity cannot use open access endpoints and vice versa (different authentication mechanisms)

## Important Implementation Details

- **Weight management**: Weights are submitted directly to the blockchain via the `ApplyWeights` background task with configurable retry logic
- **Client library**: Both `PylonClient` (sync) and `AsyncPylonClient` (async) are provided
- **Bittensor client abstraction**:
  - `AbstractBittensorClient`: Base interface for all Bittensor operations
  - `TurboBtClient`: Production implementation using turbobt library
  - `BittensorContactPool`: Manages `BittensorContactRouter` instances per wallet with connection pooling
  - `MockBittensorClient`: Testing implementation without blockchain interactions
- **Multi-identity support**: Service can operate multiple wallets/subnets simultaneously through the identity system
- **Async-first**: All operations are asynchronous using `asyncio`
- **Architecture patterns**:
  - Communicator pattern in client library (HTTP, Mock communicators)
  - Connection pooling for Bittensor clients
  - Two-tier API access (open access vs identity access)
- **Testing**: Use `nox -s test` to run all tests with proper environment configuration
- When calling any coroutine from turbobt library, ALWAYS wrap it in asyncio.shield().
