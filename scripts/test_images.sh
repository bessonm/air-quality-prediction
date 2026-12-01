#!/usr/bin/env bash
set -euo pipefail
etl_image=${ETL_IMAGE:-aifs-etl:local}
web_image=${STREAMLIT_IMAGE:-aifs-streamlit:local}
# Network disabled: this test must never call AWS or the source APIs.
docker run --rm --network none "$etl_image" --help
docker run --rm --network none --entrypoint python "$etl_image" scripts/upload_historical_data.py --help
docker run --rm --network none --entrypoint python "$web_image" scripts/train_models.py --help
docker run --rm --network none --entrypoint python "$web_image" scripts/prepare_release.py --help
docker run --rm --network none --read-only --tmpfs /tmp:mode=1777 \
  --entrypoint python "$web_image" -c '
from pathlib import Path
from streamlit.testing.v1 import AppTest
assert not Path("/app/.git").exists()
assert not Path("/app/.env").exists()
assert not Path("/app/data").exists()
assert not Path("/app/artifacts").exists()
app = AppTest.from_file("dashboard/app.py").run(timeout=30)
assert not app.exception and not app.error
assert app.info
'
container="aifs-smoke-$$"
trap 'docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$container" --network none --read-only \
  --tmpfs /tmp:mode=1777 "$web_image" >/dev/null
for _ in $(seq 1 30); do
  if docker exec "$container" python -c \
    "import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=2).read()==b'ok'" 2>/dev/null; then
    echo 'Streamlit container healthy; both images passed offline smoke tests.'
    exit 0
  fi
  sleep 2
done
docker logs "$container"
exit 1
