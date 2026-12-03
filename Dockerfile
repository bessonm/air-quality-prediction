FROM python:3.12-slim AS backend
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/matplotlib
COPY requirements-mvp.txt .
RUN pip install --no-cache-dir -r requirements-mvp.txt
COPY src/ src/
COPY scripts/ scripts/
CMD ["python", "-m", "uvicorn", "air_quality_prediction.api_prophet:app", "--host", "0.0.0.0", "--port", "8000"]

FROM backend AS mlflow
COPY requirements-mlflow.txt .
RUN pip install --no-cache-dir -r requirements-mlflow.txt
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MLFLOW_DISABLE_TELEMETRY=true MLFLOW_DISABLE_AGENT_HINT=1

FROM python:3.12-slim AS dashboard
WORKDIR /app
COPY requirements-dashboard.txt .
RUN pip install --no-cache-dir -r requirements-dashboard.txt
COPY dashboard/prophet_app.py dashboard/prophet_app.py
CMD ["python", "-m", "streamlit", "run", "dashboard/prophet_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--browser.gatherUsageStats=false"]
