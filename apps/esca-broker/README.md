# Esca Broker 🐙

The Esca Broker is the central control plane and data routing service for the Esca ecosystem. It is built with FastAPI and handles API authentication, project management, and intelligent data tiering.

## ✨ Features

- **Tiered Storage Routing**: Automatically routes payloads to Redis, MongoDB, or S3 based on size and configuration.
- **Project & API Key Management**: Securely manages isolated projects and their respective access keys.
- **High Performance**: Optimized for low-latency data ingestion and retrieval.
- **OpenAPI Documentation**: Built-in interactive documentation via Swagger UI.

## 🛠️ Tech Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL (Metadata)
- **Caching**: Redis (Tier 1)
- **NoSQL**: MongoDB (Tier 2)
- **Object Storage**: MinIO/S3 (Tier 3)

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- PostgreSQL, Redis, MongoDB, and MinIO instances (or run via Docker Compose)

### Running Locally
1. Install dependencies:
   ```bash
   uv sync
   ```
2. Set environment variables (see `.env.example` in root).
3. Start the server:
   ```bash
   uv run main.py
   ```
4. Access documentation at [http://localhost:7000/docs](http://localhost:7000/docs).

## 🐳 Docker
The broker is typically run as part of the Esca infrastructure via Docker:
```bash
docker build -t esca-broker -f apps/esca-broker/Dockerfile .
```
