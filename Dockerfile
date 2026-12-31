# syntax=docker/dockerfile:1
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    PORT=8080

WORKDIR /app

# Install uv for reproducible dependency installation
RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md ./
COPY eco_arch_agent ./eco_arch_agent

RUN uv pip install --no-cache ".[gcp]"

# Run as a non-root user for container security
RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/data /app/exports \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8080

CMD ["uvicorn", "eco_arch_agent.server:fastapi_app", "--host", "0.0.0.0", "--port", "8080"]
