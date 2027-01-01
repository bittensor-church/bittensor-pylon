# Pylon

This document covers the usage, configuration, deployment, and observability of Pylon.

## Access Modes

Pylon supports two access patterns:

### Open Access

Open access mode can be used to query the subtensor without presenting any hotkey.
It gives access to subtensor data like neurons or hyperparams,
but does not allow write operations.

Open access endpoints may require authentication via `open_access_token`,
depending on service configuration.

Open access endpoints follow the pattern `/api/v1/subnet/{netuid}/...` and do not require
an identity. See the full list at `/schema/swagger` when the service is running.

The unstable API consolidates all open-access endpoints under the `/openaccess` prefix:
- Subnet-scoped: `/api/_unstable/openaccess/subnet/{netuid}/...`
- General (subnet-agnostic): `/api/_unstable/openaccess/...` (e.g. block info, extrinsic, EVM logs)

### Identity Access

Identity is a combination of a Bittensor wallet and a subnet.
Identities are named and defined in the Pylon configuration.
Each identity is protected by its own secret token.

When authenticated with an identity token, Pylon uses the wallet defined in the identity
to perform all operations on the associated subnet.

Identity endpoints follow the pattern `/api/v1/identity/{identity_name}/subnet/{netuid}/...`.
See the full list at `/schema/swagger` when the service is running.

> **Note:** Output of respective open-access and identity endpoints may differ slightly,
> as data can depend on the hotkey presented. For example, axon info may differ when using DDOS shield.

## Configuration

All configuration is done via environment variables with the `PYLON_` prefix.
We recommend creating a `.env` file and passing it to the Docker container using `--env-file .env`.

### Core Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_BITTENSOR_NETWORK` | Bittensor network (e.g., `finney` or `ws://mylocalchain:9944`) | `finney` |
| `PYLON_BITTENSOR_ARCHIVE_NETWORK` | Archive network for historical data | `archive` |
| `PYLON_BITTENSOR_ARCHIVE_BLOCKS_CUTOFF` | Blocks threshold for switching to archive network | `300` |
| `PYLON_BITTENSOR_WALLET_PATH` | Path to wallet directory inside the container | `/root/.bittensor/wallets` |

### Access Control

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_OPEN_ACCESS_TOKEN` | Token for open access endpoints (empty = no auth required) | `""` |
| `PYLON_IDENTITIES` | JSON list of identity names to configure | `[]` |

### Identity Configuration

For each identity listed in `PYLON_IDENTITIES`, configure these variables
(replace `{NAME}` with uppercase identity name):

| Variable | Description |
|----------|-------------|
| `PYLON_ID_{NAME}_WALLET_NAME` | Wallet name (coldkey) |
| `PYLON_ID_{NAME}_HOTKEY_NAME` | Hotkey name |
| `PYLON_ID_{NAME}_NETUID` | Subnet UID |
| `PYLON_ID_{NAME}_TOKEN` | Authentication token for this identity |

**Example:**

```bash
# .env
PYLON_IDENTITIES=["sn1", "sn2"]

# Identity: sn1
PYLON_ID_SN1_WALLET_NAME=sn1_wallet
PYLON_ID_SN1_HOTKEY_NAME=sn1_hotkey
PYLON_ID_SN1_NETUID=1
PYLON_ID_SN1_TOKEN=8GOqUEjyTuYXER790bm8LpSmOIDuPvbr

# Identity: sn2
PYLON_ID_SN2_WALLET_NAME=sn2_wallet
PYLON_ID_SN2_HOTKEY_NAME=sn2_hotkey
PYLON_ID_SN2_NETUID=2
PYLON_ID_SN2_TOKEN=IEYAWl9rPQAMTV0hqAKAaQtEYqqKws5z
```

### Background tasks persistence

Some operations, such as weight submission, are executed as background tasks and persisted in a local SQLite database. 
This allows unsuccessful weight submissions to be resumed and continued after a service restart.

After the service restarts, Pylon resumes weight submission tasks only when the submitting identity 
still exists in the configuration and uses the same hotkey and netuid.

By default, the database is created inside a docker container of the service. 
Optionally, set PYLON_DATABASE_PATH to configure the database path to a local directory or a docker volume:

```bash
# .env
PYLON_DATABASE_PATH=/data/pylon.db
```
Using a docker volume:
```bash
bash docker run -d
  -v bittensor-pylon-data:/data \
  ...
```
Using a host directory:
```bash
bash docker run -d
  -v "$HOME/bitensor-pylon-data:/data" \
  ...
```


### Request Timeouts

Pylon enforces per-request timeouts via the `X-Pylon-Timeout` header. This header tells the
server how long (in seconds) the client is willing to wait for a response.

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_DEFAULT_REQUEST_TIMEOUT_SECONDS` | Timeout used when no `X-Pylon-Timeout` header is present | `60` |
| `PYLON_MAX_REQUEST_TIMEOUT_SECONDS` | Upper bound for any timeout; client-requested values are capped at this | `300` |

**How it works:**

1. If a request includes the `X-Pylon-Timeout` header, the server uses the provided value (capped at `max_request_timeout_seconds`).
2. If the header is missing, `default_request_timeout_seconds` is used.
3. If the header value is not a valid positive number, the server responds with `400 Bad Request`.
4. If the request takes longer than the effective timeout, the server responds with `504 Gateway Timeout`.

The Pylon client sets this header automatically based on its timeout configuration (see [client docs](CLIENT.md#timeouts)).

### Retry Settings

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_WEIGHTS_RETRY_ATTEMPTS` | Max retry attempts for weight submission | `200` |
| `PYLON_WEIGHTS_RETRY_DELAY_SECONDS` | Delay between retries in seconds | `1` |
| `PYLON_COMMITMENT_RETRY_ATTEMPTS` | Max retry attempts for commitment submission | `10` |
| `PYLON_COMMITMENT_RETRY_DELAY_SECONDS` | Delay between commitment retries in seconds | `1` |

### EVM

Pylon can query EVM-compatible smart contract logs via the `/api/_unstable/openaccess/evm/contracts/{contract_address}/logs` endpoint.
By default it connects to the public Bittensor EVM nodes.

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_EVM_RPC_URL` | EVM main RPC URL for recent blocks | `https://lite.chain.opentensor.ai` |
| `PYLON_EVM_ARCHIVE_RPC_URL` | EVM archive RPC URL for historical logs | `https://archive.chain.opentensor.ai` |
| `PYLON_EVM_ARCHIVE_BLOCKS_CUTOFF` | Blocks threshold for switching to archive network | `300` |

### Neuron Data per Mechanism

The at-block and latest neuron endpoints (`/block/{block_number}/neurons` and `/block/latest/neurons`, open access and identity) accept an optional `mechanism_id` query parameter, default `0`. For a non-zero mechanism, each neuron's `incentive` and `last_update` come from that mechanism's storage; all other fields are subnet-wide and unchanged. The response includes the `mechanism_id` it answers for. A mechanism the subnet does not have returns 404. Recent (cached) neurons and validators are always mechanism 0.

### Subnet Epoch

The unstable API exposes a subnet's epoch state at `/api/_unstable/openaccess/subnet/{netuid}/block/latest/epoch` and `/api/_unstable/openaccess/subnet/{netuid}/block/{block_number}/epoch`, and the same paths under `/api/_unstable/identity/{identity_name}/subnet/{netuid}`. The response carries the block, the `netuid`, the subnet's `tempo` and `last_epoch_block`, read from `SubtensorModule.Tempo` and `SubtensorModule.LastEpochBlock` at that block. `last_epoch_block` is the block of the subnet's last epoch attempt, so the next automatic epoch is due at `last_epoch_block + tempo`; it also moves without an epoch running when the tempo is changed or a slot is skipped. A block from before the runtime that stores `LastEpochBlock` returns 501. Blocks past `PYLON_BITTENSOR_ARCHIVE_BLOCKS_CUTOFF` are read from the archive node, like other block reads. A subnet that does not exist at the block returns 404. Pylon's own epoch arithmetic for weights and commit windows is unchanged and does not use these values.

### Recent Objects Caching

Pylon can cache neuron data for fast retrieval via the `/block/recent/neurons` endpoint.
This is useful for clients that need frequent access to neuron data without waiting for
blockchain queries. By default, data is cached for all subnets configured in identities.

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_RECENT_OBJECTS_SOFT_LIMIT_BLOCKS` | Soft age limit in blocks; emits warning if data is older | `100` |
| `PYLON_RECENT_OBJECTS_HARD_LIMIT_BLOCKS` | Hard age limit; returns error if data is older | `150` |
| `PYLON_RECENT_OBJECTS_REFRESH_LEAD_BLOCKS` | Blocks before soft limit to trigger cache refresh | `10` |
| `PYLON_RECENT_OBJECTS_NETUIDS` | JSON list of additional subnet UIDs to cache | `[]` |

### Monitoring

| Variable | Description | Default |
|----------|-------------|---------|
| `PYLON_METRICS_TOKEN` | Token for `/metrics` endpoint (empty = 403 Forbidden) | `""` |
| `PYLON_ENVIRONMENT` | Deployment environment name; single source of truth for Sentry and OTEL log resource attributes | `production` |
| `PYLON_SENTRY_DSN` | Sentry DSN for error tracking | `""` |
| `PYLON_SENTRY_ENVIRONMENT` | Sentry environment name; falls back to `PYLON_ENVIRONMENT` when left unset | `PYLON_ENVIRONMENT` |
| `PYLON_OTEL_DEPLOYMENT_ENVIRONMENT` | OTEL `deployment.environment.name` attribute; falls back to `PYLON_ENVIRONMENT` when left unset | `PYLON_ENVIRONMENT` |
| `PYLON_OTEL_SERVICE_VERSION` | OTEL `service.version` attribute; injected automatically at Docker build time | `""` |

## Deployment

The recommended way to run Pylon is via Docker.
The official image is available on
[Docker Hub](https://hub.docker.com/r/backenddevelopersltd/bittensor-pylon).
Make sure your `.env` file and wallet directory are accessible to the container.

### Docker

```bash
docker pull backenddevelopersltd/bittensor-pylon:latest
docker run -d \
    --env-file .env \
    -v ~/.bittensor/wallets/:/root/.bittensor/wallets \
    backenddevelopersltd/bittensor-pylon:latest
```

### Docker Compose

Create a `docker-compose.yaml` file:

```yaml
services:
  pylon:
    image: backenddevelopersltd/bittensor-pylon:latest
    restart: unless-stopped
    env_file: ./.env
    volumes:
      - ~/.bittensor/wallets/:/root/.bittensor/wallets
```

Run with:

```bash
docker compose up -d
```

## Versioning

See the [Versioning documentation](VERSIONS.md) for details on Docker image versioning,
API versioning, and the unstable API.

## Observability

### Prometheus Metrics

The service exposes Prometheus metrics at `/metrics` endpoint,
protected with Bearer token authentication.

**Configuration:**

```bash
PYLON_METRICS_TOKEN=your-secure-metrics-token
```

**Access:**

```bash
curl http://localhost:8000/metrics -H "Authorization: Bearer your-secure-metrics-token"
```

**Available Metrics:**

*HTTP API Metrics:*

| Metric | Type | Description |
|--------|------|-------------|
| `pylon_requests_total` | Counter | Total number of HTTP requests |
| `pylon_request_duration_seconds` | Histogram | HTTP request duration |
| `pylon_requests_in_progress` | Gauge | HTTP requests currently being processed |

All HTTP metrics include labels: `method`, `path`, `status_code`, `app_name`.

*Bittensor Operations Metrics:*

| Metric | Type | Description |
|--------|------|-------------|
| `pylon_bittensor_operation_duration_seconds` | Histogram | Duration of Bittensor operations |
| `pylon_bittensor_fallback_total` | Counter | Archive client fallback events |

Labels: `operation`, `status`, `uri`, `netuid`, `hotkey`, `reason`.

*EVM Operations Metrics:*

| Metric | Type | Description |
|--------|------|-------------|
| `pylon_evm_operation_duration_seconds` | Histogram | Duration of EVM contact operations |
| `pylon_evm_archive_routing_total` | Counter | EVM log query routing decisions |

Labels for `pylon_evm_operation_duration_seconds`: `operation`, `status`, `rpc_url`.
Labels for `pylon_evm_archive_routing_total`: `reason` (`archive`, `main`, or `split`).

*ApplyWeights Job Metrics:*

| Metric | Type | Description |
|--------|------|-------------|
| `pylon_apply_weights_job_duration_seconds` | Histogram | Duration of entire ApplyWeights job |
| `pylon_apply_weights_attempt_duration_seconds` | Histogram | Duration of individual weight attempts |

Labels: `operation`, `status`, `netuid`, `hotkey`.

*SetCommitment Job Metrics:*

| Metric | Type | Description |
|--------|------|-------------|
| `pylon_set_commitment_job_duration_seconds` | Histogram | Duration of entire SetCommitment job |
| `pylon_set_revealed_commitment_job_duration_seconds` | Histogram | Duration of entire SetRevealedCommitment job |

Labels: `operation`, `status`, `netuid`.

The `status` label has three possible values: `success`, `error`, or `cancelled`.

*Python Runtime Metrics:*
Standard Python process metrics are also exposed: memory usage, CPU time,
garbage collection stats, and file descriptors.

> **Tip:** Set `PROMETHEUS_DISABLE_CREATED_SERIES=True` to disable automatic `*_created`
> gauge metrics and reduce metrics output.
