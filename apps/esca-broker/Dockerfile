FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Set up a writable home and cache directory for OpenShift/K8s random UIDs
ENV HOME=/tmp
ENV UV_CACHE_DIR=/tmp/.uv-cache
ENV UV_PYTHON_INSTALL_DIR=/tmp/.uv-python

# Copy the entire workspace
COPY . .

# Sync the specific package
RUN uv sync --package esca-broker && \
    chmod -R 777 /tmp/.uv-cache && \
    (chmod -R 777 /tmp/.uv-python || true)

WORKDIR /app/apps/esca-broker

EXPOSE 7000

CMD ["uv", "run", "--no-sync", "uvicorn", "broker_app.main:app", "--host", "0.0.0.0", "--port", "7000"]
