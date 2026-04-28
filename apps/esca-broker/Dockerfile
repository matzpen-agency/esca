FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy the entire workspace
COPY . .

# Sync the specific package
RUN uv sync --package esca-broker

WORKDIR /app/apps/esca-broker

EXPOSE 7000

CMD ["uv", "run", "uvicorn", "broker_app.main:app", "--host", "0.0.0.0", "--port", "7000"]
