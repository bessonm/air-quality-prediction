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
    if '--format' in a: print('false' if a[3] == '{{.Internal}}' else 'aifs-public0')
elif a[0] == 'inspect':
    name = a[-1]
    if name not in state: code = 1
    elif '--format' in a:
        print(os.environ.get('FAKE_HEALTH', 'unhealthy') if 'Health' in a[2] else str(state[name]).lower())
elif a[0] == 'stop': state[a[1]] = False
elif a[0] == 'start': state[a[1]] = True
elif a[0] == 'rename': state[a[2]] = state.pop(a[1])
elif a[0] == 'rm': state.pop(a[-1], None)
elif a[0] == 'run':
    Path(os.environ['FAKE_RUN']).write_text(json.dumps(a))
    name = a[a.index('--name') + 1]
    if '--rm' not in a: state[name] = True
    if name == 'aifs-etl': code = 19
path.write_text(json.dumps(state))
sys.exit(code)
'''


def run_remote(tmp_path, action, initial, health='unhealthy'):
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    for name, body in [('docker', FAKE_DOCKER), ('cloud-init', '#!/bin/sh\nexit 0\n'), ('systemctl', '#!/bin/sh\nexit 0\n'), ('chown', '#!/bin/sh\nexit 0\n')]:
        path = bin_dir / name
        path.write_text(body)
        path.chmod(0o755)
    state = tmp_path / 'state.json'
    state.write_text(json.dumps(initial))
    # Only redirect temporary host paths; all operational logic is the real script.
    script = (ROOT / 'scripts/deploy_remote.sh').read_text().replace('/run/aifs-', str(tmp_path / 'aifs-')).replace(
        '/etc/systemd/system/aifs-web-firewall.service', str(tmp_path / 'firewall.service')).replace('/var/lib/aifs/release.', str(tmp_path / 'release.'))
    env = dict(os.environ, PATH=f'{bin_dir}:{os.environ["PATH"]}', FAKE_STATE=str(state),
               FAKE_RUN=str(tmp_path / 'run.json'), FAKE_HEALTH=health,
               RELEASE_ID='a' * 32, ACTION=action, IMAGE='test-image', SKIP_INGESTION='1', REGION='eu-west-3',
               BUCKET='testing', PARAMETER='/testing')
    result = subprocess.run(['bash'], input=script, text=True, env=env, capture_output=True, timeout=15)
    return result, json.loads(state.read_text())


def test_failed_deployment_restores_previous_container(tmp_path):
    result, state = run_remote(tmp_path, 'deploy', {'aifs-streamlit': True})
    assert result.returncode != 0
    assert state == {'aifs-streamlit': True}
    assert 'rolling back' in result.stdout


def test_failed_etl_cleans_up_and_restarts_dashboard(tmp_path):
    result, state = run_remote(tmp_path, 'etl', {'aifs-streamlit': True})
    assert result.returncode == 19
    assert state == {'aifs-streamlit': True}
    assert not list(tmp_path.glob('aifs-etl.*'))


def test_existing_etl_is_not_deleted_or_restarted(tmp_path):
    original = {'aifs-streamlit': False, 'aifs-etl': True}
    result, state = run_remote(tmp_path, 'etl', original)
    assert result.returncode != 0
    assert state == original


def test_successful_deployment_publishes_public_port_and_removes_previous(tmp_path):
    result, state = run_remote(tmp_path, 'deploy', {'aifs-streamlit': True}, health='healthy')
    assert result.returncode == 0, result.stderr
    assert state == {'aifs-streamlit': True}
    args = json.loads((tmp_path / 'run.json').read_text())
    assert args[args.index('-p') + 1] == '0.0.0.0:8501:8501'
    assert args[args.index('--network') + 1] == 'aifs-public'
    assert 'http://<EC2-public-IP>:8501' in result.stdout
