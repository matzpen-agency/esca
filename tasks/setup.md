# Esca Project: Master Initialization & Task Blueprint

**Project Description:** Esca is a high-performance, tiered I/O broker and secure compute service for multi-agent LLM systems. It handles heavy intermediate state (CSVs, JSONs) by routing payloads to appropriate storage tiers and returning a lightweight "smart pointer" to the LLM's context window.

## I. Architecture & Tech Stack

* **Monorepo Management:** `pnpm` (Workspaces) for Node/JS, `uv` (Workspaces) for Python.
* **Control Plane (Metadata & Auth):** PostgreSQL (managed via `SQLModel` / `Alembic`).
* **Data Plane (Tiered Storage):** * Tier 1 (<1MB): Redis
  * Tier 2 (1MB - 50MB): MongoDB
  * Tier 3 (>50MB): MinIO (Local) / AWS S3 (Production)
* **Backend Services:** Python 3.12+ / FastAPI / Asynchronous I/O.
* **Compute Sandboxing:** `e2b` Python SDK.
* **Frontend (Management Console):** React + Vite + `@tanstack/react-router` + Tailwind CSS.

---

## II. Monorepo Directory Structure

The agent should initialize the following workspace structure:

```text
esca-monorepo/
├── docker-compose.yml
├── .env.example
├── pnpm-workspace.yaml       (Defines the JS workspace for esca-console)
├── pyproject.toml            (Root uv workspace definition for Python packages/apps)
├── packages/
│   ├── esca-sdk/             (Python: Core SDK used by agents and internal services)
│   └── esca-mcp/             (Python: Model Context Protocol server exposing SDK tools)
├── apps/
│   ├── esca-broker/          (Python/FastAPI: The Phase 1 Synchronous I/O Service)
│   ├── esca-compute/         (Python/FastAPI: The Phase 2 Warden/Code Execution Service)
│   └── esca-console/         (React + Vite + TanStack Router: Management UI)
└── scripts/                  (Init scripts, db migrations via Alembic)
```

---

## III. Local Infrastructure (`docker-compose.yml`)

The agent must configure a `docker-compose.yml` with the following services to support local development:

1. **`postgres`** (`postgres:16-alpine` | Port: `5432`): Control Plane for SQLModel tables.
2. **`redis`** (`redis:7-alpine` | Port: `6379`): Tier 1 Data Plane and API Auth Cache.
3. **`mongodb`** (`mongo:7.0` | Port: `27017`): Tier 2 Data Plane.
4. **`minio`** (`minio/minio` | Ports: `9000`, `9001`): Tier 3 Data Plane (Local S3 mock). Command: `server /data --console-address ":9001"`.
5. **`esca-broker`** (Builds `./apps/esca-broker` | Port: `8000`): Depends on Postgres, Redis, Mongo, MinIO.
6. **`esca-compute`** (Builds `./apps/esca-compute` | Port: `8001`): Depends on esca-broker, Postgres, MinIO.

---

## IV. Phased Task List (Epics)

### Epic 1: Foundation & Shared SDK (`packages/esca-sdk`)

* **Task 1.1: Repo Initialization:** * Initialize root with `uv init --workspace` and configure `pyproject.toml` to track `./apps/*` and `./packages/*`.
  * Initialize JS workspace with `pnpm init` and create `pnpm-workspace.yaml`.
* **Task 1.2: Control Plane Data Models (SQLModel):** Define the relational schema using asynchronous `SQLModel`. The core tables must include `Project`, `ApiKey`, and `EscaPointer`. *Agent Directive: Ensure `EscaPointer` connects the relational world (Postgres) to the physical storage world via fields like `tier` (redis|mongo|s3) and `physical_location`.*
* **Task 1.3: Alembic Configuration:** Setup Alembic in `/scripts/alembic`. *Agent Directive: Configure `env.py` to import `SQLModel` and use `SQLModel.metadata`. Configure for asynchronous migrations using `context.configure(connection=connection, target_metadata=target_metadata)`.*
* **Task 1.4: Storage Clients:** Implement asynchronous wrapper clients in the SDK for Redis, MongoDB (`motor`), and S3 (`aiobotocore`).

### Epic 2: The Esca Broker (`apps/esca-broker`)

* **Task 2.1: API Authentication & DI:** Create FastAPI middleware to validate `Authorization: Bearer <API_KEY>`. Inject an async Postgres session to look up the key, and cache the validation in Redis.
* **Task 2.2: Tiered Routing Logic (`POST /esca/save`):** * Calculate payload size.
  * Route bytes/JSON to Redis (<1MB), Mongo (1-50MB), or S3/MinIO (>50MB).
  * Write the metadata record (the pointer) to Postgres via SQLModel.
  * Return the generated `esca_id`.
* **Task 2.3: Weighted Quota Enforcement:** Before saving, calculate Weighted Storage Units (e.g., S3=1x, Mongo=10x, Redis=100x). Check against the project's allocated quota in Postgres. Reject with `507 Insufficient Storage` if exceeded.
* **Task 2.4: Retrieval Endpoints (`GET /esca/{id}`):** Query Postgres to find the `tier` and `physical_location`, then fetch and stream the payload from the corresponding data plane.

### Epic 3: The Code Executer (`apps/esca-compute`)

* **Task 3.1: Warden API Setup:** Initialize a separate FastAPI service that accepts Code Execution requests containing a target `esca_id` and LLM instructions.
* **Task 3.2: Direct Storage Access (Presigned URLs):** Query Postgres to confirm file location. If S3, generate an S3 Presigned Read URL for the target `esca_id` to prevent the compute service from proxying heavy data streams.
* **Task 3.3: e2b Sandbox Integration:** Integrate the `e2b` Python SDK. Spawn a sandboxed environment, inject the Presigned URL, and execute generated Pandas/Numpy analysis code securely.
* **Task 3.4: Result Finalization:** Capture artifacts (`stdout`, CSVs, images) from the e2b sandbox. Route these back to the `Esca Broker` via the SDK's `save()` method to generate new Esca Pointers.

### Epic 4: Agent Integration & Management UI

* **Task 4.1: Esca MCP Server (`packages/esca-mcp`):** Build an MCP server wrapping the `esca-sdk`. Expose the tools `esca_save_data`, `esca_load_head`, and `esca_run_analysis` for LLM consumption.
* **Task 4.2: Admin API:** Add admin endpoints to the Esca Broker for creating Projects, Users, and API keys in Postgres.
* **Task 4.3: Console Initialization (`apps/esca-console`):** Create the frontend using `pnpm create vite esca-console --template react-ts`.
* **Task 4.4: Routing & UI:** Install `@tanstack/react-router` and configure file-based routing. Build dashboards to visualize Redis vs. Mongo vs. S3 usage by querying the Esca Broker admin endpoints.

---

### V. Critical Directives for Coding Agent

1. **Strict Async:** All FastAPI route handlers and database interactions must be `async`. Use `AsyncSession` for SQLModel, `motor` for MongoDB, and `aiobotocore` for S3. Do not block the main thread.
2. **No Leaky Abstractions:** The `esca-compute` service must NEVER write directly to Postgres or Mongo. It reads directly from S3 via presigned URLs for speed, but writes its output back through the `esca-broker` API to maintain strict quota enforcement and metadata integrity.
