# Esca SDK 🐙

The Esca Python SDK provides a simple, asynchronous client for interacting with the Esca Broker.

## 📦 Installation

```bash
pip install esca-sdk
# OR using uv
uv add esca-sdk
```

## 🚀 Quick Start

```python
import asyncio
from esca_sdk import EscaClient

async def main():
    # Initialize the client
    client = EscaClient(
        api_key="your_api_key_here",
        base_url="http://localhost:7010"
    )

    # Save data to Esca
    payload = b"Hello, Esca!"
    result = await client.save_data(payload)
    esca_id = result["esca_id"]
    print(f"Saved payload with ID: {esca_id}")

    # Load data back
    data = await client.load_head(esca_id)
    print(f"Retrieved data: {data.decode()}")

    # Close the client
    await client.close()

if __name__ == "__main__":
    asyncio.run(main())
```

## 🛠️ API Reference

### `EscaClient(api_key, base_url)`
- `api_key`: Your Esca project API key.
- `base_url`: The URL of the Esca Broker (defaults to `http://localhost:8000`).

### `async save_data(payload: bytes)`
Saves raw binary data to the Esca broker. It automatically determines the appropriate storage tier based on the payload size.

### `async load_head(esca_id: str)`
Retrieves the raw payload data for the given Esca ID.

## 🛠️ Packaging

To package the SDK for manual distribution or upload to a private repository (e.g., Artifactory), you can use `uv`:

```bash
# From the repository root
uv build --package esca-sdk

# OR from inside the packages/esca-sdk directory
uv build
```

The build artifacts (`.whl` and `.tar.gz`) will be generated in the `packages/esca-sdk/dist/` directory.
