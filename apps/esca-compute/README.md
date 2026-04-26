# Esca Compute 🐙

Esca Compute is the execution engine for processing data stored in Esca. It provides a secure, sandboxed environment for running Python code on large payloads without bloating the LLM's context.

## ✨ Features

- **Isolated Execution**: Runs code in temporary Docker containers to ensure security and resource isolation.
- **Direct Data Access**: Code running in the sandbox can access Esca payloads directly via the `get_data()` helper.
- **Result Persistence**: Execution results (STDOUT and return values) are automatically saved back to Esca.

## 🛠️ How it Works

1. **Trigger**: An execution request is sent to the Compute service with an `esca_id` and Python `code`.
2. **Setup**: The service pulls the required data from the Esca Broker.
3. **Sandbox**: A Docker container is spun up with the data mounted/injected.
4. **Execution**: The Python code is executed within the container.
5. **Cleanup**: The container is destroyed, and the result is returned to the caller.

## 🚀 Getting Started

### Prerequisites
- Docker (must have access to `/var/run/docker.sock`)
- Python 3.10+

### Running Locally
1. Install dependencies:
   ```bash
   uv sync
   ```
2. Start the service:
   ```bash
   uv run main.py
   ```

## 🐳 Docker Configuration
The compute service requires access to the host's Docker daemon to manage sandboxes:
```yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```
