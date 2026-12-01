#!/usr/bin/env bash
set -euo pipefail
etl_image=${ETL_IMAGE:-airroute-etl:local}
web_image=${STREAMLIT_IMAGE:-airroute-streamlit:local}
# Network disabled: this test must never call AWS or the source APIs.
docker run --rm --network none "$etl_image" --help
docker run --rm --network none --read-only --tmpfs /tmp:mode=1777 \
  --entrypoint python "$web_image" -c '
from pathlib import Path
from streamlit.testing.v1 import AppTest
assert not Path("/app/.git").exists()
assert not Path("/app/.env").exists()
assert not Path("/app/data").exists()
assert len(list(Path("/app/artifacts").rglob("*.csv"))) == 4
app = AppTest.from_file("dashboard/app.py").run(timeout=30)
assert not app.exception and not app.error
app.sidebar.selectbox[0].select("PM25").run(timeout=30)
assert not app.exception and not app.error
'
container="airroute-smoke-$$"
trap 'docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$container" --network none --read-only \
  --tmpfs /tmp:mode=1777 "$web_image" >/dev/null
for attempt in $(seq 1 30); do
  if docker exec "$container" python -c \
    "import urllib.request; assert urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=2).read()==b'ok'" 2>/dev/null; then
    echo 'Streamlit container healthy; both images passed offline smoke tests.'
    exit 0
  fi
  sleep 2
done
docker logs "$container"
exit 1
