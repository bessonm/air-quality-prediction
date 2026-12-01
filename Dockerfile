# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.10 AS uv
FROM python:3.12-slim-bookworm AS base
ARG GIT_REVISION=unknown
ENV AIRROUTE_CODE_REVISION=$GIT_REVISION
LABEL org.opencontainers.image.revision=$GIT_REVISION
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" HOME=/tmp
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app

FROM base AS etl
RUN uv sync --no-cache --locked --only-group etl --no-install-project
COPY src/ ./src/
COPY scripts/run_pipeline.py scripts/ingest_geodair.py scripts/ingest_meteofrance.py \
     scripts/ingest_openmeteo.py scripts/transform_pollution.py scripts/transform_weather.py \
     scripts/merge_datasets.py scripts/validate_data.py scripts/upload_historical_data.py ./scripts/
RUN mkdir /app/logs && chown app:app /app/logs
USER app
ENTRYPOINT ["python", "scripts/run_pipeline.py"]

FROM base AS dashboard
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN uv sync --no-cache --locked --only-group dashboard --no-install-project
COPY dashboard/app.py ./dashboard/app.py
COPY src/ ./src/
COPY scripts/train_models.py scripts/prepare_release.py ./scripts/
ENV PYTHONPATH=/app/src MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR=false MLFLOW_ENABLE_TELEMETRY=false
USER app
EXPOSE 8501
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=6 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=2)"
CMD ["streamlit", "run", "dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
