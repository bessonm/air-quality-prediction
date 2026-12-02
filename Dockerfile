FROM python:3.12-slim AS backend
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/matplotlib
COPY requirements-mvp.txt .
RUN pip install --no-cache-dir -r requirements-mvp.txt
COPY src/ src/
COPY scripts/ scripts/
CMD ["python", "-m", "uvicorn", "air_quality_prediction.api_prophet:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.12-slim AS dashboard
WORKDIR /app
COPY requirements-dashboard.txt .
RUN pip install --no-cache-dir -r requirements-dashboard.txt
COPY dashboard/prophet_app.py dashboard/prophet_app.py
CMD ["python", "-m", "streamlit", "run", "dashboard/prophet_app.py", "--server.address=0.0.0.0", "--server.port=8501", "--browser.gatherUsageStats=false"]
