"""Offline checks: fake credentials, Stubber, and strict mocks; never an AWS account."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import boto3
from botocore.stub import Stubber
import pytest

from aws_skeleton import Skeleton, main, one, owned, tags, validate_image
from init_s3 import initialize_bucket, PREFIXES
from render_iam import policies

BUCKET = 'aifs-test-bucket'
ACCOUNT = '123456789012'


def client(service):
    return boto3.client(service, region_name='eu-west-3', aws_access_key_id='testing', aws_secret_access_key='testing')


def skeleton():
    obj = Skeleton.__new__(Skeleton)
    obj.args = SimpleNamespace(project='aifs-project', region='eu-west-3', bucket=BUCKET,
                               command='destroy', parameter='/aifs-project/geodair-api-key')
    obj.name = 'aifs-project-eu-west-3'
    obj.tags = tags(obj.args.project)
    obj.filters = [{'Name': f'tag:{t["Key"]}', 'Values': [t['Value']]} for t in obj.tags]
    obj.session = Mock()
    obj.ec2 = client('ec2')
    obj.iam = client('iam')
    return obj


def test_plan_and_unapproved_changes_never_connect_to_aws(capsys):
    with patch('aws_skeleton.boto3.Session', side_effect=AssertionError('AWS forbidden')):
        for action in ['plan', 'up', 'destroy', 'stop']:
            main([action, '--bucket', BUCKET])
        with pytest.raises(SystemExit, match='acknowledge-costs'):
            main(['up', '--bucket', BUCKET, '--apply'])
    assert 'PLAN ONLY' in capsys.readouterr().out


def test_image_reference_is_digest_and_repository_scoped():
    image = 'ghcr.io/bessonm/air-quality-prediction-etl@sha256:' + 'a' * 64
    assert validate_image(image, 'etl', 'bessonm/air-quality-prediction') == image
    for bad in [image + '; echo hacked', image.replace('@sha256:', ':latest#'), image.replace('bessonm', 'other')]:
        with pytest.raises(ValueError):
            validate_image(bad, 'etl', 'bessonm/air-quality-prediction')


def test_duplicate_or_unowned_resources_are_refused():
    with pytest.raises(RuntimeError, match='Multiple'):
        one([{}, {}], 'instances')
    assert owned({'Tags': tags('aifs-project')}, 'aifs-project')
    assert not owned({'Tags': tags('another')}, 'aifs-project')
    with pytest.raises(RuntimeError, match='ownership'):
        skeleton().require_owned({'Tags': []})


def test_bucket_reuse_is_idempotent_and_preserves_encryption():
    s3, sts = client('s3'), client('sts')
    session = SimpleNamespace(region_name='eu-west-3', client=lambda name: {'s3': s3, 'sts': sts}[name])
    expected = {'Bucket': BUCKET, 'ExpectedBucketOwner': ACCOUNT}
    with Stubber(sts) as identity, Stubber(s3) as stub:
        for _ in range(2):
            identity.add_response('get_caller_identity', {'Account': ACCOUNT}, {})
            stub.add_response('head_bucket', {}, expected)
            stub.add_response('get_bucket_location', {'LocationConstraint': 'eu-west-3'}, expected)
            stub.add_response('put_public_access_block', {}, {**expected, 'PublicAccessBlockConfiguration': {
                'BlockPublicAcls': True, 'IgnorePublicAcls': True, 'BlockPublicPolicy': True, 'RestrictPublicBuckets': True}})
            stub.add_response('get_bucket_encryption', {'ServerSideEncryptionConfiguration': {'Rules': [
                {'ApplyServerSideEncryptionByDefault': {'SSEAlgorithm': 'aws:kms', 'KMSMasterKeyID': 'existing-key'}}]}}, expected)
            for prefix in PREFIXES:
                stub.add_response('head_object', {}, {**expected, 'Key': prefix})
            assert initialize_bucket(session, BUCKET) == BUCKET
        stub.assert_no_pending_responses()
        identity.assert_no_pending_responses()


def test_bucket_access_denied_never_triggers_creation():
    s3, sts = client('s3'), client('sts')
    session = SimpleNamespace(region_name='eu-west-3', client=lambda name: {'s3': s3, 'sts': sts}[name])
    with Stubber(sts) as identity, Stubber(s3) as stub:
        identity.add_response('get_caller_identity', {'Account': ACCOUNT}, {})
        stub.add_client_error('head_bucket', service_error_code='403', http_status_code=403,
                              expected_params={'Bucket': BUCKET, 'ExpectedBucketOwner': ACCOUNT})
        with pytest.raises(Exception, match='403'):
            initialize_bucket(session, BUCKET, create=True)


def test_destroy_absent_is_repeatable_and_never_uses_s3():
    obj = skeleton()
    with Stubber(obj.ec2) as ec2, Stubber(obj.iam) as iam:
        for _ in range(2):
            ec2.add_response('describe_instances', {'Reservations': []}, {'Filters': obj.filters + [
                {'Name': 'instance-state-name', 'Values': ['pending', 'running', 'stopping', 'stopped']}]})
            for method, key in [('describe_security_groups', 'SecurityGroups'), ('describe_route_tables', 'RouteTables'),
                                ('describe_subnets', 'Subnets'), ('describe_internet_gateways', 'InternetGateways'), ('describe_vpcs', 'Vpcs')]:
                ec2.add_response(method, {key: []}, {'Filters': obj.filters})
            iam.add_client_error('get_instance_profile', service_error_code='NoSuchEntity', expected_params={'InstanceProfileName': obj.name})
            iam.add_client_error('get_role', service_error_code='NoSuchEntity', expected_params={'RoleName': obj.name})
            obj.destroy()
        obj.session.client.assert_not_called()
        ec2.assert_no_pending_responses()
        iam.assert_no_pending_responses()


def test_destroy_only_project_resources_in_dependency_order():
    obj = skeleton()
    obj.instance = Mock(return_value={'InstanceId': 'i-owned', 'State': {'Name': 'running'}})
    obj.ec2 = Mock()
    obj.iam = Mock()
    obj.find = Mock(side_effect=[
        {'GroupId': 'sg-owned'},
        {'RouteTableId': 'rtb-owned', 'Associations': [{'Main': False, 'RouteTableAssociationId': 'assoc-owned'}]},
        {'SubnetId': 'subnet-owned'},
        {'InternetGatewayId': 'igw-owned', 'Attachments': [{'VpcId': 'vpc-owned'}]},
        {'VpcId': 'vpc-owned'},
    ])
    obj.iam.get_instance_profile.return_value = {'InstanceProfile': {'Tags': obj.tags, 'Roles': [{'RoleName': obj.name}]}}
    obj.iam.get_role.return_value = {'Role': {'Tags': obj.tags}}
    obj.destroy()
    obj.ec2.terminate_instances.assert_called_once_with(InstanceIds=['i-owned'])
    obj.ec2.delete_subnet.assert_called_once_with(SubnetId='subnet-owned')
    obj.ec2.delete_vpc.assert_called_once_with(VpcId='vpc-owned')
    obj.session.client.assert_not_called()


def test_boundary_and_deploy_role_cannot_delete_s3_or_grant_iam():
    docs = policies(ACCOUNT, 'eu-west-3', 'aifs-project', BUCKET,
                    'repo:bessonm/air-quality-prediction:environment:aws-skeleton')
    for key in ['instance-boundary', 'deploy-policy']:
        actions = {a for s in docs[key]['Statement'] for a in s['Action']}
        assert not any(a.startswith(('iam:', 's3:Delete', 'ec2:Run')) for a in actions)
    trust = docs['trust']['Statement'][0]['Condition']['StringEquals']
    assert trust['token.actions.githubusercontent.com:aud'] == 'sts.amazonaws.com'
    assert '*' not in trust['token.actions.githubusercontent.com:sub']
    create_role = next(s for s in docs['infra-policy']['Statement'] if s['Action'] == ['iam:CreateRole'])
    assert create_role['Condition']['StringEquals']['iam:PermissionsBoundary'].endswith('-boundary')
    # IAM limits total inline role policy size to 10,240 non-whitespace characters.
    assert len(json.dumps(docs['infra-policy'], separators=(',', ':'))) < 10240


@pytest.mark.parametrize('previous_ports', [None, [], [
    {'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22, 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}]])
def test_network_reconciles_public_port_idempotently(previous_ports):
    obj = skeleton()
    obj.args.vpc_cidr = '10.42.0.0/16'
    obj.args.subnet_cidr = '10.42.1.0/24'
    obj.ec2 = Mock()
    obj.find = Mock(side_effect=[
        {'VpcId': 'vpc-owned', 'CidrBlock': obj.args.vpc_cidr},
        {'InternetGatewayId': 'igw-owned', 'Attachments': [{'VpcId': 'vpc-owned'}]},
        {'VpcId': 'vpc-owned', 'RouteTableId': 'rtb-owned',
         'Routes': [{'DestinationCidrBlock': '0.0.0.0/0', 'GatewayId': 'igw-owned'}],
         'Associations': [{'SubnetId': 'subnet-owned'}]},
        {'VpcId': 'vpc-owned', 'SubnetId': 'subnet-owned', 'CidrBlock': obj.args.subnet_cidr},
        {'VpcId': 'vpc-owned', 'GroupId': 'sg-owned', 'IpPermissions': [
            {'IpProtocol': 'tcp', 'FromPort': 8501, 'ToPort': 8501, 'IpRanges': [{'CidrIp': '0.0.0.0/0'}],
             'Ipv6Ranges': [], 'PrefixListIds': [], 'UserIdGroupPairs': []}], 'IpPermissionsEgress': [
            {'IpProtocol': 'tcp', 'FromPort': 443, 'ToPort': 443, 'IpRanges': [{'CidrIp': '0.0.0.0/0'}],
             'Ipv6Ranges': [], 'PrefixListIds': [], 'UserIdGroupPairs': []}]},
    ])
    resources = list(obj.find.side_effect)
    desired = resources[-1]['IpPermissions']
    if previous_ports is not None:
        resources[-1]['IpPermissions'] = previous_ports
    obj.find.side_effect = resources
    assert obj.network() == ('subnet-owned', 'sg-owned')
    if previous_ports is None:
        assert [c[0] for c in obj.ec2.mock_calls] == ['modify_vpc_attribute']
    else:
        obj.ec2.authorize_security_group_ingress.assert_called_once_with(
            GroupId='sg-owned', IpPermissions=[{k: v for k, v in desired[0].items() if v != []}])
        if previous_ports:
            obj.ec2.revoke_security_group_ingress.assert_called_once_with(
                GroupId='sg-owned', IpPermissions=previous_ports)
        else:
            obj.ec2.revoke_security_group_ingress.assert_not_called()
    obj.ec2.create_security_group.assert_not_called()


def test_ineligible_instance_fails_before_network_mutations():
    obj = skeleton()
    obj.args.instance_type = 't3.micro'
    obj.ec2 = Mock()
    obj.ec2.describe_instance_types.return_value = {'InstanceTypes': [
        {'FreeTierEligible': False, 'ProcessorInfo': {'SupportedArchitectures': ['arm64']}}]}
    with pytest.raises(ValueError, match='x86_64'):
        obj.up()
    obj.session.client.assert_not_called()
    obj.ec2.run_instances.assert_not_called()
    obj.ec2.create_vpc.assert_not_called()


def test_stopped_instance_is_not_duplicated_by_up():
    obj = skeleton()
    obj.args.instance_type = 't3.micro'
    obj.eligible_image = Mock(return_value={})
    obj.instance = Mock(return_value={'InstanceId': 'i-owned', 'InstanceType': 't3.micro',
        'SubnetId': 'subnet-owned', 'IamInstanceProfile': {'Arn': 'profile-owned'}, 'State': {'Name': 'stopped'}})
    obj.role = Mock(return_value='profile-owned')
    obj.network = Mock(return_value=('subnet-owned', 'sg-owned'))
    obj.ec2 = Mock()
    with patch('aws_skeleton.initialize_bucket') as initialize:
        assert obj.up()['state'] == 'stopped'
        initialize.assert_called_once_with(obj.session, BUCKET, create=True)
    obj.ec2.run_instances.assert_not_called()
    obj.ec2.start_instances.assert_not_called()


def test_ssm_failed_command_propagates_failure():
    obj = skeleton()
    obj.ssm = Mock()
    obj.ssm.send_command.return_value = {'Command': {'CommandId': 'command-test'}}
    obj.ssm.get_command_invocation.return_value = {'Status': 'Failed', 'StandardErrorContent': 'pipeline failed'}
    with pytest.raises(RuntimeError, match='Failed'):
        obj.run_command('i-owned', 'exit 1')
    request = obj.ssm.send_command.call_args.kwargs
    assert request['InstanceIds'] == ['i-owned']
    assert request['DocumentName'] == 'AWS-RunShellScript'


def test_ec2_botocore_supports_required_free_tier_fields():
    ec2 = client('ec2')
    for operation, container in [('DescribeInstanceTypes', 'InstanceTypes'), ('DescribeImages', 'Images')]:
        shape = ec2.meta.service_model.operation_model(operation).output_shape.members[container].member
        assert 'FreeTierEligible' in shape.members


@pytest.mark.parametrize('region', ['eu-west-3', 'us-east-1'])
def test_missing_bucket_created_privately_in_requested_region(region):
    s3, sts = client('s3'), client('sts')
    session = SimpleNamespace(region_name=region, client=lambda name: {'s3': s3, 'sts': sts}[name])
    expected = {'Bucket': BUCKET, 'ExpectedBucketOwner': ACCOUNT}
    with Stubber(sts) as identity, Stubber(s3) as stub:
        identity.add_response('get_caller_identity', {'Account': ACCOUNT}, {})
        stub.add_client_error('head_bucket', service_error_code='404', http_status_code=404,
                              expected_params=expected)
        create = {'Bucket': BUCKET}
        if region != 'us-east-1':
            create['CreateBucketConfiguration'] = {'LocationConstraint': region}
        stub.add_response('create_bucket', {}, create)
        stub.add_response('get_bucket_location', {'LocationConstraint': region} if region != 'us-east-1' else {}, expected)
        stub.add_response('put_public_access_block', {}, {**expected, 'PublicAccessBlockConfiguration': {
            'BlockPublicAcls': True, 'IgnorePublicAcls': True, 'BlockPublicPolicy': True, 'RestrictPublicBuckets': True}})
        stub.add_response('get_bucket_encryption', {'ServerSideEncryptionConfiguration': {'Rules': [
            {'ApplyServerSideEncryptionByDefault': {'SSEAlgorithm': 'AES256'}}]}}, expected)
        for prefix in PREFIXES:
            stub.add_client_error('head_object', service_error_code='404', http_status_code=404,
                                  expected_params={**expected, 'Key': prefix})
            stub.add_response('put_object', {}, {**expected, 'Key': prefix, 'Body': b''})
        assert initialize_bucket(session, BUCKET, create=True) == BUCKET
        stub.assert_no_pending_responses()
        identity.assert_no_pending_responses()


@pytest.mark.parametrize('region', ['eu-west-3', 'us-east-1'])
def test_bucket_creation_permission_is_scoped_to_infra_bucket_and_region(region):
    docs = policies(ACCOUNT, region, 'aifs-project', BUCKET,
                    'repo:bessonm/air-quality-prediction:environment:aws-skeleton')
    statements = docs['infra-policy']['Statement']
    create = next(s for s in statements if 's3:CreateBucket' in s['Action'])
    assert create['Resource'] == f'arn:aws:s3:::{BUCKET}'
    assert create['Condition'] == ({'Null': {'s3:LocationConstraint': 'true'}} if region == 'us-east-1'
                                   else {'StringEquals': {'s3:LocationConstraint': region}})
    ingress = next(s for s in statements if 'ec2:AuthorizeSecurityGroupIngress' in s['Action'])
    assert ingress['Condition']['StringEquals']['ec2:ResourceTag/Project'] == 'aifs-project'
    for key in ['instance-boundary', 'deploy-policy']:
        assert all('s3:CreateBucket' not in s['Action'] for s in docs[key]['Statement'])
    assert all(not a.startswith('s3:Delete') for s in statements for a in s['Action'])


@pytest.mark.parametrize('state, ip, url', [
    ('running', '203.0.113.10', 'http://203.0.113.10:8501'),
    ('running', None, None), ('stopped', '203.0.113.10', None),
])
def test_status_exposes_current_public_url_only_when_running(state, ip, url):
    obj = skeleton()
    obj.instance = Mock(return_value={'InstanceId': 'i-owned', 'InstanceType': 't3.micro',
                                     'State': {'Name': state}, 'PublicIpAddress': ip})
    assert obj.status()['streamlit_url'] == url
