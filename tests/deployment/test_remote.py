"""Exercise remote rollback/cleanup with fake commands, never Docker or AWS."""
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FAKE_DOCKER = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
path = Path(os.environ['FAKE_STATE'])
state = json.loads(path.read_text())
a = sys.argv[1:]
code = 0
if a[0] == 'network':
    if '--format' in a: print('true')
elif a[0] == 'inspect':
    name = a[-1]
    if name not in state: code = 1
    elif '--format' in a:
        print('unhealthy' if 'Health' in a[2] else str(state[name]).lower())
elif a[0] == 'stop': state[a[1]] = False
elif a[0] == 'start': state[a[1]] = True
elif a[0] == 'rename': state[a[2]] = state.pop(a[1])
elif a[0] == 'rm': state.pop(a[-1], None)
elif a[0] == 'run':
    name = a[a.index('--name') + 1]
    state[name] = True
    if name == 'airroute-etl': code = 19
path.write_text(json.dumps(state))
sys.exit(code)
'''


def run_remote(tmp_path, action, initial):
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    for name, body in [('docker', FAKE_DOCKER), ('cloud-init', '#!/bin/sh\nexit 0\n')]:
        path = bin_dir / name
        path.write_text(body)
        path.chmod(0o755)
    state = tmp_path / 'state.json'
    state.write_text(json.dumps(initial))
    # Only redirect temporary host paths; all operational logic is the real script.
    script = (ROOT / 'scripts/deploy_remote.sh').read_text().replace('/run/airroute-', str(tmp_path / 'airroute-'))
    env = dict(os.environ, PATH=f'{bin_dir}:{os.environ["PATH"]}', FAKE_STATE=str(state),
               ACTION=action, IMAGE='test-image', SKIP_INGESTION='1', REGION='eu-west-3',
               BUCKET='testing', PARAMETER='/testing')
    result = subprocess.run(['bash'], input=script, text=True, env=env, capture_output=True, timeout=15)
    return result, json.loads(state.read_text())


def test_failed_deployment_restores_previous_container(tmp_path):
    result, state = run_remote(tmp_path, 'deploy', {'airroute-streamlit': True})
    assert result.returncode != 0
    assert state == {'airroute-streamlit': True}
    assert 'rolling back' in result.stdout


def test_failed_etl_cleans_up_and_restarts_dashboard(tmp_path):
    result, state = run_remote(tmp_path, 'etl', {'airroute-streamlit': True})
    assert result.returncode == 19
    assert state == {'airroute-streamlit': True}
    assert not list(tmp_path.glob('airroute-etl.*'))


def test_existing_etl_is_not_deleted_or_restarted(tmp_path):
    original = {'airroute-streamlit': False, 'airroute-etl': True}
    result, state = run_remote(tmp_path, 'etl', original)
    assert result.returncode != 0
    assert state == original
