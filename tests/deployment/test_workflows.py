from pathlib import Path
import subprocess

import yaml

ROOT = Path(__file__).resolve().parents[2]


def workflow(name):
    # BaseLoader preserves the GitHub key 'on' rather than YAML 1.1 boolean True.
    return yaml.load((ROOT / '.github/workflows' / name).read_text(), Loader=yaml.BaseLoader)


def test_aws_workflows_are_manual_protected_and_serialized():
    for name in ['infra.yml', 'deploy.yml', 'etl.yml']:
        doc = workflow(name)
        assert set(doc['on']) == {'workflow_dispatch'}
        assert doc['permissions'] == {'contents': 'read', 'id-token': 'write'}
        assert doc['concurrency']['group'] == 'airroute-aws-skeleton'
        assert doc['jobs']['run']['environment'] == 'aws-skeleton'
        assert doc['on']['workflow_dispatch']['inputs']['acknowledge_costs']['default'] == 'false'


def test_ci_never_gets_aws_oidc_and_forks_cannot_publish():
    doc = workflow('ci.yml')
    assert 'pull_request' in doc['on']
    assert 'pull_request_target' not in doc['on']
    assert 'id-token' not in doc['permissions']
    publish = doc['jobs']['publish']
    assert publish['needs'] == 'verify'
    assert 'head.repo.full_name == github.repository' in publish['if']


def test_shell_syntax_in_workflows_and_remote_scripts():
    for path in (ROOT / '.github/workflows').glob('*.yml'):
        doc = workflow(path.name)
        for job in doc['jobs'].values():
            for step in job['steps']:
                if 'run' in step:
                    subprocess.run(['bash', '-n'], input=step['run'], text=True, check=True)
    for name in ['deploy_remote.sh', 'ec2-user-data.sh', 'test_images.sh']:
        subprocess.run(['bash', '-n', str(ROOT / 'scripts' / name)], check=True)
