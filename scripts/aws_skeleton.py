"""One EC2 + private S3, managed with boto3. No AWS calls for plan or --help."""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import time

import boto3
from botocore.exceptions import ClientError

from init_s3 import initialize_bucket, PREFIXES

MANAGER = 'aifs-boto3'
SSM_CORE = 'arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore'
ROOT = Path(__file__).resolve().parent


def tags(project):
    return [{'Key': 'Project', 'Value': project}, {'Key': 'ManagedBy', 'Value': MANAGER}]


def owned(resource, project):
    actual = {t['Key']: t['Value'] for t in resource.get('Tags', [])}
    return all(actual.get(t['Key']) == t['Value'] for t in tags(project))


def one(items, kind):
    if len(items) > 1:
        raise RuntimeError(f'Multiple project {kind}: refusing ambiguous mutation')
    return items[0] if items else None


def missing(error):
    return error.response['Error']['Code'] in ('NoSuchEntity', 'NoSuchEntityException')


def validate_image(image, component, repository):
    pattern = rf'ghcr\.io/{re.escape(repository)}-{component}@sha256:[0-9a-f]{{64}}'
    if not re.fullmatch(pattern, image or ''):
        raise ValueError(f'Expected immutable image ghcr.io/{repository}-{component}@sha256:<64 hex digits>')
    return image


def instance_policy(bucket, region, account, parameter):
    return {'Version': '2012-10-17', 'Statement': [
        {'Effect': 'Allow', 'Action': ['s3:GetBucketLocation'], 'Resource': f'arn:aws:s3:::{bucket}'},
        {'Effect': 'Allow', 'Action': ['s3:ListBucket'], 'Resource': f'arn:aws:s3:::{bucket}',
         'Condition': {'StringLike': {'s3:prefix': [p + '*' for p in PREFIXES]}}},
        {'Effect': 'Allow', 'Action': ['s3:GetObject', 's3:PutObject'],
         'Resource': [f'arn:aws:s3:::{bucket}/{p}*' for p in PREFIXES]},
        {'Effect': 'Allow', 'Action': ['ssm:GetParameter'],
         'Resource': f'arn:aws:ssm:{region}:{account}:parameter{parameter}'},
        {'Effect': 'Allow', 'Action': ['kms:Decrypt'],
         'Resource': f'arn:aws:kms:{region}:{account}:key/*',
         'Condition': {'StringEquals': {
             'kms:ViaService': f'ssm.{region}.amazonaws.com',
             'kms:EncryptionContext:PARAMETER_ARN': f'arn:aws:ssm:{region}:{account}:parameter{parameter}'}}},
    ]}


class Skeleton:
    def __init__(self, args, session=None):
        self.args = args
        self.session = session or boto3.Session(region_name=args.region)
        self.ec2 = self.session.client('ec2')
        self.iam = self.session.client('iam')
        self.ssm = self.session.client('ssm')
        self.account = self.session.client('sts').get_caller_identity()['Account']
        self.name = f'{args.project}-{args.region}'
        self.boundary = f'arn:aws:iam::{self.account}:policy/{self.name}-boundary'
        self.tags = tags(args.project)
        self.filters = [{'Name': f'tag:{t["Key"]}', 'Values': [t['Value']]} for t in self.tags]

    def find(self, operation, key, extra=()):
        result = []
        for page in self.ec2.get_paginator(operation).paginate(Filters=self.filters + list(extra)):
            result.extend(page[key])
        return one(result, key)

    def instance(self):
        result = []
        filters = self.filters + [{'Name': 'instance-state-name', 'Values': ['pending', 'running', 'stopping', 'stopped']}]
        for page in self.ec2.get_paginator('describe_instances').paginate(Filters=filters):
            result.extend(i for r in page['Reservations'] for i in r['Instances'])
        return one(result, 'instances')

    def tag_spec(self, kind):
        return [{'ResourceType': kind, 'Tags': self.tags + [{'Key': 'Name', 'Value': self.name}]}]

    def require_owned(self, resource):
        if not owned(resource, self.args.project):
            raise RuntimeError('Refusing to adopt or delete a resource without the project ownership tags')

    def role(self):
        trust = {'Version': '2012-10-17', 'Statement': [{
            'Effect': 'Allow', 'Principal': {'Service': 'ec2.amazonaws.com'}, 'Action': 'sts:AssumeRole',
        }]}
        try:
            role = self.iam.get_role(RoleName=self.name)['Role']
            self.require_owned(role)
            if role.get('PermissionsBoundary', {}).get('PermissionsBoundaryArn') != self.boundary:
                raise RuntimeError('Existing instance role lacks the expected permissions boundary')
        except ClientError as error:
            if not missing(error):
                raise
            self.iam.create_role(RoleName=self.name, AssumeRolePolicyDocument=json.dumps(trust), Tags=self.tags, PermissionsBoundary=self.boundary)
        self.iam.update_assume_role_policy(RoleName=self.name, PolicyDocument=json.dumps(trust))
        self.iam.attach_role_policy(RoleName=self.name, PolicyArn=SSM_CORE)
        self.iam.put_role_policy(RoleName=self.name, PolicyName='aifs-data', PolicyDocument=json.dumps(
            instance_policy(self.args.bucket, self.args.region, self.account, self.args.parameter)))
        try:
            profile = self.iam.get_instance_profile(InstanceProfileName=self.name)['InstanceProfile']
            self.require_owned(profile)
        except ClientError as error:
            if not missing(error):
                raise
            profile = self.iam.create_instance_profile(InstanceProfileName=self.name, Tags=self.tags)['InstanceProfile']
        roles = [r['RoleName'] for r in profile['Roles']]
        if roles and roles != [self.name]:
            raise RuntimeError('Instance profile contains a different role')
        if not roles:
            self.iam.add_role_to_instance_profile(InstanceProfileName=self.name, RoleName=self.name)
        return profile['Arn']

    def network(self):
        vpc = self.find('describe_vpcs', 'Vpcs')
        if not vpc:
            vpc = self.ec2.create_vpc(CidrBlock=self.args.vpc_cidr, TagSpecifications=self.tag_spec('vpc'))['Vpc']
            self.ec2.get_waiter('vpc_available').wait(VpcIds=[vpc['VpcId']])
        if vpc['CidrBlock'] != self.args.vpc_cidr:
            raise ValueError('Existing VPC CIDR differs: destroy/recreate deliberately instead of replacing it')
        vpc_id = vpc['VpcId']
        self.ec2.modify_vpc_attribute(VpcId=vpc_id, EnableDnsSupport={'Value': True})
        gateway = self.find('describe_internet_gateways', 'InternetGateways')
        if not gateway:
            gateway = self.ec2.create_internet_gateway(TagSpecifications=self.tag_spec('internet-gateway'))['InternetGateway']
        gateway_id = gateway['InternetGatewayId']
        attachments = gateway.get('Attachments', [])
        if attachments and any(a['VpcId'] != vpc_id for a in attachments):
            raise RuntimeError('Project gateway attached to another VPC')
        if not attachments:
            self.ec2.attach_internet_gateway(InternetGatewayId=gateway_id, VpcId=vpc_id)
        table = self.find('describe_route_tables', 'RouteTables')
        if not table:
            table = self.ec2.create_route_table(VpcId=vpc_id, TagSpecifications=self.tag_spec('route-table'))['RouteTable']
        if table['VpcId'] != vpc_id:
            raise RuntimeError('Project route table belongs to another VPC')
        default = next((r for r in table['Routes'] if r.get('DestinationCidrBlock') == '0.0.0.0/0'), None)
        if default and default.get('GatewayId') != gateway_id:
            raise RuntimeError('Unexpected default route in project VPC')
        if not default:
            self.ec2.create_route(RouteTableId=table['RouteTableId'], DestinationCidrBlock='0.0.0.0/0', GatewayId=gateway_id)
        subnet = self.find('describe_subnets', 'Subnets')
        if not subnet:
            subnet = self.ec2.create_subnet(VpcId=vpc_id, CidrBlock=self.args.subnet_cidr,
                TagSpecifications=self.tag_spec('subnet'))['Subnet']
        if subnet['VpcId'] != vpc_id or subnet['CidrBlock'] != self.args.subnet_cidr:
            raise RuntimeError('Existing project subnet configuration differs')
        if not any(a.get('SubnetId') == subnet['SubnetId'] for a in table.get('Associations', [])):
            self.ec2.associate_route_table(RouteTableId=table['RouteTableId'], SubnetId=subnet['SubnetId'])
        group = self.find('describe_security_groups', 'SecurityGroups')
        if not group:
            result = self.ec2.create_security_group(VpcId=vpc_id, GroupName=self.name,
                Description='AirRoute: public Streamlit on TCP 8501; HTTPS egress',
                TagSpecifications=self.tag_spec('security-group'))
            group = self.ec2.describe_security_groups(GroupIds=[result['GroupId']])['SecurityGroups'][0]
        if group['VpcId'] != vpc_id:
            raise RuntimeError('Project security group belongs to another VPC')
        group_id = group['GroupId']
        ingress = [{'IpProtocol': 'tcp', 'FromPort': 8501, 'ToPort': 8501,
                    'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}]
        actual_ingress = [{k: v for k, v in rule.items() if v != []}
                          for rule in group.get('IpPermissions', [])]
        if actual_ingress != ingress:
            if group.get('IpPermissions'):
                self.ec2.revoke_security_group_ingress(GroupId=group_id, IpPermissions=group['IpPermissions'])
            self.ec2.authorize_security_group_ingress(GroupId=group_id, IpPermissions=ingress)
        desired = [{'IpProtocol': 'tcp', 'FromPort': 443, 'ToPort': 443, 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}]
        actual = [{k: v for k, v in rule.items() if v != []} for rule in group.get('IpPermissionsEgress', [])]
        if actual != desired:
            if group.get('IpPermissionsEgress'):
                self.ec2.revoke_security_group_egress(GroupId=group_id, IpPermissions=group['IpPermissionsEgress'])
            self.ec2.authorize_security_group_egress(GroupId=group_id, IpPermissions=desired)
        return subnet['SubnetId'], group_id

    def eligible_image(self):
        info = self.ec2.describe_instance_types(InstanceTypes=[self.args.instance_type])['InstanceTypes'][0]
        if 'x86_64' not in info['ProcessorInfo']['SupportedArchitectures']:
            raise ValueError('Choose an x86_64 instance; review costs before provisioning')
        image = self.ssm.get_parameter(Name='/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64')['Parameter']['Value']
        images = self.ec2.describe_images(ImageIds=[image], Owners=['amazon'])['Images']
        if len(images) != 1:
            raise ValueError('Expected one Amazon Linux AMI')
        return images[0]

    def up(self):
        # Read-only checks before any resource creation, including S3 access.
        image = self.eligible_image()
        existing = self.instance()
        if existing and existing['InstanceType'] != self.args.instance_type:
            raise ValueError('Existing instance type differs: no implicit resize or replacement')
        initialize_bucket(self.session, self.args.bucket, create=True)
        profile = self.role()
        subnet, group = self.network()
        if existing:
            if existing.get('SubnetId') != subnet or existing.get('IamInstanceProfile', {}).get('Arn') != profile:
                raise RuntimeError('Existing instance does not match the project subnet/profile')
            print('Instance already exists; no second instance will be created. Use start if stopped.')
            return self.status()
        token = hashlib.sha256(f'{self.name}:{subnet}:{image["ImageId"]}:{self.args.instance_type}'.encode()).hexdigest()
        request = dict(ImageId=image['ImageId'], InstanceType=self.args.instance_type, MinCount=1, MaxCount=1,
            ClientToken=token, IamInstanceProfile={'Arn': profile},
            NetworkInterfaces=[{'DeviceIndex': 0, 'SubnetId': subnet, 'Groups': [group],
                                'AssociatePublicIpAddress': True, 'DeleteOnTermination': True}],
            MetadataOptions={'HttpTokens': 'required', 'HttpPutResponseHopLimit': 2, 'HttpEndpoint': 'enabled'},
            BlockDeviceMappings=[{'DeviceName': image['RootDeviceName'], 'Ebs': {
                'VolumeSize': self.args.disk_gib, 'VolumeType': 'gp3', 'Encrypted': True, 'DeleteOnTermination': True}}],
            TagSpecifications=self.tag_spec('instance') + self.tag_spec('volume') + self.tag_spec('network-interface'),
            UserData=(ROOT / 'ec2-user-data.sh').read_text())
        if self.args.instance_type.startswith(('t2.', 't3.')):
            request['CreditSpecification'] = {'CpuCredits': 'standard'}
        for attempt in range(12):
            try:
                instance = self.ec2.run_instances(**request)['Instances'][0]
                break
            except ClientError as error:
                if error.response['Error']['Code'] not in ('InvalidParameterValue', 'InvalidIamInstanceProfile.NotFound') or 'instance profile' not in str(error).lower() or attempt == 11:
                    raise
                time.sleep(10)  # IAM propagation; same client token on retries.
        instance_id = instance['InstanceId']
        print(f'Created {instance_id}; waiting for SSM and Docker bootstrap', flush=True)
        self.ec2.get_waiter('instance_running').wait(InstanceIds=[instance_id])
        self.wait_ssm(instance_id)
        self.run_command(instance_id, 'cloud-init status --wait\ndocker info >/dev/null', timeout=900)
        return self.status()

    def status(self):
        instance = self.instance()
        result = {'project': self.args.project, 'region': self.args.region, 'bucket_preserved': self.args.bucket}
        if instance:
            result.update(instance_id=instance['InstanceId'], state=instance['State']['Name'],
                          instance_type=instance['InstanceType'])
            public_ip = instance.get('PublicIpAddress') if instance['State']['Name'] == 'running' else None
            result.update(public_ip=public_ip,
                          streamlit_url=f'http://{public_ip}:8501' if public_ip else None)
        else:
            result['state'] = 'absent'
        print(json.dumps(result, indent=2))
        return result

    def wait_ssm(self, instance_id):
        for _ in range(60):
            items = self.ssm.describe_instance_information(Filters=[{'Key': 'InstanceIds', 'Values': [instance_id]}])['InstanceInformationList']
            if items and items[0]['PingStatus'] == 'Online':
                return
            time.sleep(10)
        raise TimeoutError('SSM not online; inspect bootstrap/network/IAM, then retry. Resources still exist.')

    def run_command(self, instance_id, body, timeout=900):
        command = self.ssm.send_command(InstanceIds=[instance_id], DocumentName='AWS-RunShellScript',
            Comment=f'{self.args.project}: {self.args.command}', TimeoutSeconds=120,
            Parameters={'commands': ["bash <<'AIFS_SCRIPT'\nset -euo pipefail\n" + body + '\nAIFS_SCRIPT'],
                        'executionTimeout': [str(timeout)]})['Command']['CommandId']
        print(f'SSM command: {command}', flush=True)
        deadline = time.monotonic() + timeout + 180
        try:
            while time.monotonic() < deadline:
                try:
                    result = self.ssm.get_command_invocation(CommandId=command, InstanceId=instance_id)
                except self.ssm.exceptions.InvocationDoesNotExist:
                    time.sleep(5)
                    continue
                if result['Status'] not in ('Pending', 'InProgress', 'Delayed', 'Cancelling'):
                    print(result.get('StandardOutputContent', ''))
                    if result['Status'] != 'Success':
                        print(result.get('StandardErrorContent', ''))
                        raise RuntimeError(f'SSM command {command}: {result["Status"]}')
                    return
                time.sleep(5)
            raise TimeoutError(f'SSM command {command} exceeded client deadline')
        except (KeyboardInterrupt, TimeoutError):
            self.ssm.cancel_command(CommandId=command, InstanceIds=[instance_id])
            raise

    def change_state(self, start):
        instance = self.instance()
        if not instance:
            if start:
                raise RuntimeError('No instance; provision it first')
            return self.status()
        instance_id = instance['InstanceId']
        state = instance['State']['Name']
        if state == 'pending':
            self.ec2.get_waiter('instance_running').wait(InstanceIds=[instance_id])
            state = 'running'
        if state == 'stopping':
            self.ec2.get_waiter('instance_stopped').wait(InstanceIds=[instance_id])
            state = 'stopped'
        if start and state == 'stopped':
            self.ec2.start_instances(InstanceIds=[instance_id])
            self.ec2.get_waiter('instance_running').wait(InstanceIds=[instance_id])
        elif not start and state == 'running':
            self.ec2.stop_instances(InstanceIds=[instance_id])
            self.ec2.get_waiter('instance_stopped').wait(InstanceIds=[instance_id])
        return self.status()

    def destroy(self):
        # S3 is deliberately never called here. All discovery uses ownership tags.
        instance = self.instance()
        if instance:
            self.ec2.terminate_instances(InstanceIds=[instance['InstanceId']])
            self.ec2.get_waiter('instance_terminated').wait(InstanceIds=[instance['InstanceId']])
        group = self.find('describe_security_groups', 'SecurityGroups')
        if group:
            for attempt in range(30):
                try:
                    self.ec2.delete_security_group(GroupId=group['GroupId'])
                    break
                except ClientError as error:
                    if error.response['Error']['Code'] != 'DependencyViolation' or attempt == 29:
                        raise
                    time.sleep(5)
        table = self.find('describe_route_tables', 'RouteTables')
        if table:
            for association in table.get('Associations', []):
                if association.get('Main'):
                    raise RuntimeError('Refusing to delete a project route table promoted to main')
                self.ec2.disassociate_route_table(AssociationId=association['RouteTableAssociationId'])
            self.ec2.delete_route_table(RouteTableId=table['RouteTableId'])
        subnet = self.find('describe_subnets', 'Subnets')
        if subnet:
            self.ec2.delete_subnet(SubnetId=subnet['SubnetId'])
        gateway = self.find('describe_internet_gateways', 'InternetGateways')
        vpc = self.find('describe_vpcs', 'Vpcs')
        if gateway:
            for attachment in gateway.get('Attachments', []):
                if not vpc or attachment['VpcId'] != vpc['VpcId']:
                    raise RuntimeError('Refusing to detach gateway from an unowned VPC')
                self.ec2.detach_internet_gateway(InternetGatewayId=gateway['InternetGatewayId'], VpcId=vpc['VpcId'])
            self.ec2.delete_internet_gateway(InternetGatewayId=gateway['InternetGatewayId'])
        if vpc:
            # AWS refuses if unexpected non-default dependencies remain; never delete those.
            self.ec2.delete_vpc(VpcId=vpc['VpcId'])
        try:
            profile = self.iam.get_instance_profile(InstanceProfileName=self.name)['InstanceProfile']
        except ClientError as error:
            if not missing(error):
                raise
        else:
            self.require_owned(profile)
            for role in profile['Roles']:
                if role['RoleName'] != self.name:
                    raise RuntimeError('Unexpected role in project instance profile')
                self.iam.remove_role_from_instance_profile(InstanceProfileName=self.name, RoleName=self.name)
            self.iam.delete_instance_profile(InstanceProfileName=self.name)
        try:
            role = self.iam.get_role(RoleName=self.name)['Role']
        except ClientError as error:
            if not missing(error):
                raise
        else:
            self.require_owned(role)
            try:
                self.iam.detach_role_policy(RoleName=self.name, PolicyArn=SSM_CORE)
            except ClientError as error:
                if not missing(error):
                    raise
            try:
                self.iam.delete_role_policy(RoleName=self.name, PolicyName='aifs-data')
            except ClientError as error:
                if not missing(error):
                    raise
            self.iam.delete_role(RoleName=self.name)
        print('Compute/network destroyed. S3, OIDC bootstrap and Geodair parameter were preserved.')

    def remote(self):
        args = self.args
        component = 'streamlit' if args.command == 'deploy' else 'etl'
        validate_image(args.image, component, args.repository)
        instance = self.instance()
        if not instance or instance['State']['Name'] != 'running':
            raise RuntimeError('Start/provision the project instance before deployment or ETL')
        self.wait_ssm(instance['InstanceId'])
        env = {'ACTION': args.command, 'IMAGE': args.image, 'BUCKET': args.bucket,
               'REGION': args.region, 'PARAMETER': args.parameter,
               'SKIP_INGESTION': '1' if args.skip_ingestion else '0',
               'RELEASE_ID': args.release or ''}
        body = '\n'.join(f'export {k}={shlex.quote(v)}' for k, v in env.items())
        body += '\n' + (ROOT / 'deploy_remote.sh').read_text()
        self.run_command(instance['InstanceId'], body, timeout=7200 if args.command == 'etl' else 900)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'status', 'up', 'start', 'stop', 'destroy', 'deploy', 'etl'])
    parser.add_argument('--project', default='aifs-project')
    parser.add_argument('--region', default=os.getenv('AWS_DEFAULT_REGION', 'eu-west-3'))
    parser.add_argument('--bucket', default=os.getenv('AIR_QUALITY_BUCKET'), required=not os.getenv('AIR_QUALITY_BUCKET'))
    parser.add_argument('--instance-type', default='t3.small')
    parser.add_argument('--disk-gib', type=int, default=20, choices=range(8, 31))
    parser.add_argument('--vpc-cidr', default='10.42.0.0/16')
    parser.add_argument('--subnet-cidr', default='10.42.1.0/24')
    parser.add_argument('--repository', default='bessonm/air-quality-prediction')
    parser.add_argument('--image')
    parser.add_argument('--release', help='Immutable model release ID produced by training')
    parser.add_argument('--parameter', help='Existing SSM SecureString for Geodair; default /<project>/geodair-api-key')
    parser.add_argument('--skip-ingestion', action='store_true')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--acknowledge-costs', action='store_true')
    args = parser.parse_args(argv)
    if not re.fullmatch(r'[a-z][a-z0-9-]{2,23}', args.project):
        parser.error('project must be a lowercase slug, 3 to 24 characters')
    if not re.fullmatch(r'[a-z]{2}-[a-z]+-\d', args.region):
        parser.error('standard commercial AWS region required')
    if not re.fullmatch(r'[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]', args.bucket):
        parser.error('invalid bucket name')
    args.parameter = args.parameter or f'/{args.project}/geodair-api-key'
    if not re.fullmatch(r'/[a-zA-Z0-9_./-]+', args.parameter):
        parser.error('invalid SSM parameter name')
    if not re.fullmatch(r'[a-z0-9_.-]+/[a-z0-9_.-]+', args.repository):
        parser.error('repository must be owner/name in lowercase')
    vpc = ipaddress.ip_network(args.vpc_cidr)
    subnet = ipaddress.ip_network(args.subnet_cidr)
    if vpc.version != 4 or subnet.version != 4 or not subnet.subnet_of(vpc) or not 16 <= vpc.prefixlen <= subnet.prefixlen <= 28:
        parser.error('provide an IPv4 VPC /16 to /28 and a contained subnet')
    if args.command == 'deploy' and not re.fullmatch(r'[a-f0-9]{32}', args.release or ''):
        parser.error('deploy requires --release with the 32-character ID produced by training')
    if args.command in ('deploy', 'etl'):
        validate_image(args.image, 'streamlit' if args.command == 'deploy' else 'etl', args.repository)
    return args


def main(argv=None):
    args = parse_args(argv)
    if args.command == 'plan' or (args.command != 'status' and not args.apply):
        print(json.dumps({'mode': 'PLAN ONLY; no AWS calls', 'operation': args.command,
            'project': args.project, 'region': args.region, 'bucket': args.bucket,
            'bucket_initialization': 'up creates the bucket if absent; existing data is preserved',
            'instance_type': args.instance_type, 'disk_gib': args.disk_gib,
            'vpc_cidr': args.vpc_cidr, 'subnet_cidr': args.subnet_cidr,
            'ingress': 'TCP 8501 from 0.0.0.0/0; public Streamlit over HTTP',
            'costs': 'EC2, EBS, public IPv4, S3 requests/storage/transfers may be billed. FreeTierEligible is not a guarantee.'}, indent=2))
        return
    if args.command in ('up', 'start', 'deploy', 'etl') and not args.acknowledge_costs:
        raise SystemExit('Explicit --acknowledge-costs required after manual Free Tier/billing review')
    skeleton = Skeleton(args)
    if args.command == 'start':
        skeleton.change_state(True)
    elif args.command == 'stop':
        skeleton.change_state(False)
    elif args.command in ('deploy', 'etl'):
        skeleton.remote()
    else:
        getattr(skeleton, args.command)()


if __name__ == '__main__':
    main()
