# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.13.10 AS uv
FROM python:3.12-slim-bookworm AS base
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
     scripts/merge_datasets.py scripts/validate_data.py ./scripts/
RUN mkdir /app/logs && chown app:app /app/logs
USER app
ENTRYPOINT ["python", "scripts/run_pipeline.py"]

FROM base AS dashboard
RUN uv sync --no-cache --locked --only-group dashboard --no-install-project
COPY dashboard/app.py ./dashboard/app.py
COPY artifacts/cnn_lstm/forecast/NO2_forecast.csv \
     artifacts/cnn_lstm/forecast/PM25_forecast.csv \
     artifacts/cnn_lstm/forecast/benchmark_multihorizon.csv \
     artifacts/cnn_lstm/forecast/prediction_coverage.csv ./artifacts/cnn_lstm/forecast/
# Fail clearly if Git LFS objects were not downloaded before building.
RUN python -c "from pathlib import Path; files=list(Path('artifacts').rglob('*.csv')); assert len(files)==4; assert all(not p.read_text().startswith('version https://git-lfs') for p in files), 'Run git lfs pull before building'"
USER app
EXPOSE 8501
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=6 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=2)"
CMD ["streamlit", "run", "dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]
