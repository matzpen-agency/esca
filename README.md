# Esca 🐙

Esca is a high-performance, framework-agnostic payload broker and compute service designed to eliminate context bloat in multi-agent LLM architectures. It provides a tiered storage system and a sandboxed execution environment for secure, offline-ready code execution.

## 🏗️ Architecture

Esca is built on a modular architecture consisting of a **Control Plane** for metadata management and a **Data Plane** for high-efficiency payload handling.

### Services
- **Esca Broker**: The central API gateway (FastAPI) that manages projects, API keys, and routes data to the appropriate storage tiers.
- **Esca Compute**: A sandboxed execution service that runs Python code in isolated Docker containers, processing Esca payloads securely.
- **Esca Console**: A modern React-based web dashboard for managing projects, monitoring stats, and managing API keys.

### Data Tiers
Esca implements a three-tier storage strategy to balance performance and capacity:
1. **Tier 1 (Hot)**: Redis-backed in-memory storage for low-latency, transient data.
2. **Tier 2 (Warm)**: MongoDB-backed document storage for structured, medium-term data.
3. **Tier 3 (Cold)**: MinIO/S3-backed object storage for large payloads and long-term retention.

### Project Management & Retention
Esca allows you to define custom retention policies per project:
- **Automatic Purge**: Data pointers and physical payloads are automatically cleaned up based on the project's retention period.
- **Validation**: Retention periods can range from 1 hour to 7 days (configurable via `MIN_RETENTION_HOURS` and `MAX_RETENTION_HOURS`).
- **Quota Management**: Monitor and manage storage quotas per project via the Admin Dashboard.

## 🚀 Getting Started

### Prerequisites
- Docker & Docker Compose
- Python 3.10+ (for local development)
- [uv](https://github.com/astral-sh/uv) (recommended for Python package management)

### Setup
1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-repo/esca.git
   cd esca
   ```

2. **Configure Environment**:
   ```bash
   cp .env.example .env
   # Edit .env if necessary to change default passwords or ports
   ```

3. **Start the Infrastructure**:
   ```bash
   docker compose up --build
   ```

4. **Access the Console**:
   Open [http://localhost:5173](http://localhost:5173) in your browser.

## 💻 Resource Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **CPU**   | 2 Cores | 4 Cores     |
| **RAM**   | 4 GB    | 8 GB+       |
| **Disk**  | 10 GB   | 50 GB+      |

*Note: Resource usage scales with the size and frequency of payloads being processed.*

## 🔐 Security & Advanced Configuration

Esca supports enterprise-grade connection modes for its storage backends and authentication:

### TLS & Mutual TLS (mTLS)
You can configure Esca to use custom CAs and client certificates for connecting to Postgres, MongoDB, Redis, and S3.
- **Custom CA**: Set `CA_CERT_PATH` to a `.crt` file to trust a custom root for all backend connections.
- **Database mTLS**: Use `PG_TLS_*` and `MONGO_TLS_*` variables to provide client certificates for authenticated database access.

To test these features locally, use the provided TLS test suite:
```bash
./scripts/gen_certs.sh
docker compose -f docker-compose.tls.yml up
```

### SSO / OIDC
Esca supports Google and Keycloak (or any OIDC provider) for user authentication. Enable them in your `.env` file by setting `ENABLE_GOOGLE` or `ENABLE_KEYCLOAK` to `true`.

## 📦 Project Structure

- `apps/`: Containerized services (Broker, Compute, Console).
- `packages/`: Shared libraries and SDKs.
  - `esca-sdk`: Python client for interacting with Esca.
  - `esca-core`: Core drivers and shared logic.
  - `esca-mcp`: Model Context Protocol server integration.
- `scripts/`: Utility scripts for verification and maintenance.

## 📦 Building & Distribution

To package the Python SDK for manual distribution or upload to a private repository (e.g., Artifactory), use the following command:

```bash
uv build --package esca-sdk
```

This will generate the `.whl` and `.tar.gz` artifacts in `packages/esca-sdk/dist/`.

## 📜 License
[Insert License Information]
