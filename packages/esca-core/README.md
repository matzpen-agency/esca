# Esca Core

`esca-core` provides the foundational building blocks for the Esca ecosystem, including data models, storage drivers, and shared utility functions.

## 🛠️ Components

### Storage Drivers
The core package implements abstract and concrete drivers for the three storage tiers:
- **Redis Driver**: High-speed, transient data handling.
- **MongoDB Driver**: Document-based storage for flexible data structures.
- **S3/MinIO Driver**: Object storage for large-scale payloads.

### Models
Shared Pydantic models for:
- Projects & API Keys
- Storage Metadata
- Compute Payload Specifications
- Execution Results

## 📦 Usage

This package is intended to be used as a dependency by other Esca services (Broker, Compute) and the SDK.

```python
from esca_core.storage import get_driver_for_tier
from esca_core.models import Project

# Example: Getting a driver
driver = get_driver_for_tier(1) # Redis
```

## 🧪 Development

To run tests for the core package:
```bash
uv run pytest packages/esca-core/tests
```
