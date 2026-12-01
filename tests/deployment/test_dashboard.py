from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_renders_forecast_and_controls_without_git():
    root = Path(__file__).resolve().parents[2]
    app = AppTest.from_file(str(root / 'dashboard/app.py')).run(timeout=30)
    assert not app.exception
    assert not app.error
    app.sidebar.selectbox[0].select('PM25')
    app.sidebar.slider[0].set_value(3)
    app.sidebar.selectbox[1].select(80)
    app.run(timeout=30)
    assert not app.exception
    assert not app.error
