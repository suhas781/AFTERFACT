FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/apps/api

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml AFTERFACT_README_v1.1.md ./
COPY apps/api ./apps/api
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini
COPY benchmark ./benchmark
COPY scripts ./scripts

RUN pip install --upgrade pip \
    && pip install ".[dev]"

EXPOSE 8000

CMD ["uvicorn", "afterfact.main:app", "--host", "0.0.0.0", "--port", "8000"]
