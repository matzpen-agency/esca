# frontend

## 1. Global UI Shell (The Viewport)

* **Route:** `__root.tsx` (Applies to all pages)
* **Features:**
  * **Persistent Sidebar:** Collapsible left navigation using `abyss-800` background. Includes links to Dashboard, Projects, API Keys, and System Health.
  * **Top Bar (Header):** Shows current active environment, breadcrumbs for navigation, and a user profile/logout dropdown.
  * **Theme Engine:** Enforces the dark mode "Abyss" color palette globally.
  * **Toast Notifications:** Flash `bio-cyan` for success or `esca-glow` (yellow) for warnings when actions complete.

---

## 2. The Dashboard (Global Overview)

* **Route:** `/`
* **Features:**
  * **Aggregate Metric Cards:** Top-level stats showing Total Projects, Active API Keys, and Total Weighted Storage Units Consumed.
  * **Tier Distribution Visualizer:** A glowing, segmented bar chart or donut chart showing the split of physical data across the tiers:
    * Tier 1 (Redis): Highlighted in aggressive `esca-glow`.
    * Tier 2 (Mongo): Highlighted in `bio-cyan`.
    * Tier 3 (S3/MinIO): Subdued in `text-muted`.
  * **Recent Activity Feed:** A scrolling list of the latest system events (e.g., "Key Revoked," "Project Quota Exceeded").

---

## 3. Project Management

* **Route:** `/projects/index.tsx` (Project List)
* **Features:**
  * **Data Table:** List of all projects, showing Owner, Storage Quota Utilization (progress bar), and Status.
  * **Create Project Action:** Primary button opening a modal to define a new project namespace and allocate a max storage quota limit.

* **Route:** `/projects/$projectId.tsx` (Project Detail View)
* **Features:**
  * **Project Analytics:** Granular view of storage consumed specifically by this project's agents.
  * **Associated Keys List:** A sub-table showing only the API keys scoped to this specific project.
  * **Danger Zone:** Options to archive the project or purge all associated deep storage (soft delete vs. hard delete).

---

## 4. API Credentials & Access

* **Route:** `/keys/index.tsx`
* **Features:**
  * **Credential Table:** Displays Key Name, Masked Token (`esca_***1234`), Associated Project, Creation Date, and Last Used timestamp.
  * **Key Generation Flow:** A critical flow modal.
    1. Select Target Project.
    2. Set Rate Limits (e.g., requests per second).
    3. Generate.
    4. **One-Time Display:** Show the full raw key in a high-contrast `JetBrains Mono` text block with a "Copy to Clipboard" button (triggering a cyan glow effect). Warn the user it will never be shown again.
  * **Revocation Action:** Instantly disable a key, cutting off the agent's access to the Esca broker.

---

## 5. System Health & Observability (Phase 2 Prep)

* **Route:** `/system/index.tsx`
* **Features:**
  * **I/O Latency Metrics:** Visualize the P99 latency of `POST /esca/save` operations to monitor if the synchronous Python threadpool is bottlenecking.
  * **Storage Integrity:** Show raw byte counts of the connected data planes (Redis cache size, Mongo DB size, MinIO bucket size) to ensure they align with the logical Postgres Control Plane metadata.
  * **Service Status:** Simple glowing dots indicating if the connection to Postgres, Redis, Mongo, and MinIO is active.

---

## Component Task List for the Coding Agent

To build the above pages efficiently, the agent should first build these reusable UI primitives in a `src/components/ui/` directory:

* [ ] **`Card`**: Base container with `bg-abyss-800 border-trench-border`.
* [ ] **`Button`**: Variants for Primary (Yellow Glow), Secondary (Cyan Outline), and Destructive (Red Outline).
* [ ] **`DataTable`**: A reusable, paginated table component using TanStack Table, styled with subtle border separators.
* [ ] **`ProgressBar`**: For quota visualization. Turns from cyan to yellow to red as it approaches 100%.
* [ ] **`Modal`**: A backdrop-blurred (`backdrop-blur-md`) overlay for creation flows.
* [ ] **`CodeBlock`**: A specialized display box for API keys and `esca_id` pointers using the monospace font.
