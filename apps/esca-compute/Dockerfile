FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy the entire workspace
COPY . .

# Sync the specific package
RUN uv sync --package esca-compute

WORKDIR /app/apps/esca-compute

EXPOSE 7001

CMD ["uv", "run", "uvicorn", "compute_app.main:app", "--host", "0.0.0.0", "--port", "7001"]
