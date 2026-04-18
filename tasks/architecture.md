# architecture

Here is the complete architectural overview, organized by system layers and data flow.

## 1. Client / Access Layer (The Consumers)

This layer represents the external entities that interact with the Esca system.

* **Agent Graph**
  * **Tech Stack:** Python / MCP (Model Context Protocol)
  * **Goal:** The primary consumer. These are your LLM-powered orchestrators and sub-agents. They use the Esca SDK/MCP to save heavy tool outputs and retrieve data summaries, keeping their context windows clean.
* **Esca Console**
  * **Tech Stack:** React, Vite, TanStack Router, Tailwind
  * **Goal:** The human interface. A dashboard for system administrators to manage projects, generate API keys, monitor tiered storage usage, and enforce weighted quotas.

---

## 2. API Core (The Engine)

These are your active, managed backend microservices that handle the logic, routing, and heavy lifting.

* **Esca Broker (The Lure)**
  * **Tech Stack:** Python, FastAPI
  * **Goal:** The central nervous system. It acts as a synchronous I/O router. When data arrives, it calculates the size, enforces project quotas, routes the physical bytes to the correct storage tier, and saves the logical metadata pointer.
* **Esca Compute (The Jaws)**
  * **Tech Stack:** Python, FastAPI, e2b (Sandboxing)
  * **Goal:** The secure execution environment. It receives instructions from the Agent Graph, spawns isolated Python/Pandas sandboxes, fetches data directly from deep storage, runs complex analysis, and outputs the summarized results.

---

## 3. Control Plane (The Brain)

This layer handles strict relational logic, state management, and permissions. It never stores the actual payload data.

* **PostgreSQL Database**
  * **Tech Stack:** Postgres, SQLModel, Alembic
  * **Goal:** The relational source of truth. It stores Users, Projects, API Keys, Quota allocations, and the "Esca Pointers" (the critical mapping that connects an `esca_id` to its physical location in Mongo, Redis, or S3).

---

## 4. Data Plane / Tiered Storage (The Belly)

This is where the actual bytes of the tool results and files live. The Broker routes data here based on size.

* **Tier 1: Redis (The High-Speed Current)**
  * **Tech Stack:** In-Memory Cache
  * **Goal:** Sub-millisecond, ephemeral storage for tiny payloads (< 1MB) and fast caching for API Key validation.
* **Tier 2: MongoDB (The Reef)**
  * **Tech Stack:** Document Database
  * **Goal:** Flexible storage for mid-weight, structured JSON payloads (1MB - 50MB) that are too big for memory but too small to justify S3 overhead.
* **Tier 3: MinIO / S3 (The Abyss)**
  * **Tech Stack:** Object Storage
  * **Goal:** Bulk, persistent storage for massive data dumps, large CSVs, and complete web scrapes (> 50MB). MinIO is used locally to mock S3 behavior.

---

## 5. Critical Data & Metadata Flows

Understanding the difference between how data moves versus how metadata moves is key to the system's performance.

* **Standard Ingest:** The Agent Graph sends a payload to the Broker. The Broker writes the **Data** to a Tier (e.g., Mongo) and writes the **Metadata** (the pointer) to Postgres.
* **Compute Read (Direct Access):** When Esca Compute analyzes a file, it does *not* ask the Broker for the file. It asks the Broker for an S3 Presigned URL (Metadata), and then the sandbox downloads the **Data** directly from S3.
* **Compute Write (Through the Broker):** When Esca Compute finishes its analysis, it sends the resulting **Data** back *through* the Broker. This ensures quotas are enforced and the new metadata pointer is correctly registered in Postgres.
