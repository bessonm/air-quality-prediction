from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_dashboard_without_release_explains_bootstrap(monkeypatch, tmp_path):
    monkeypatch.setenv('AIRROUTE_RELEASE_DIR', str(tmp_path))
    root = Path(__file__).resolve().parents[2]
    app = AppTest.from_file(str(root / 'dashboard/app.py')).run(timeout=30)
    assert not app.exception
    assert not app.error
    assert 'Aucun modèle déployé' in app.info[0].value
