"""Generate bootstrap IAM documents locally. Does not connect to AWS."""
import argparse
import json
from pathlib import Path
import re

from aws_skeleton import instance_policy, MANAGER, SSM_CORE
from init_s3 import PREFIXES


def statement(actions, resource, condition=None):
    value = {'Effect': 'Allow', 'Action': actions, 'Resource': resource}
    if condition:
        value['Condition'] = condition
    return value


def document(statements):
    return {'Version': '2012-10-17', 'Statement': statements}


def policies(account, region, project, bucket, subject, instance_type='t3.small', parameter=None):
    name = f'{project}-{region}'
    ec2 = f'arn:aws:ec2:{region}:{account}'
    iam = f'arn:aws:iam::{account}'
    ssm = f'arn:aws:ssm:{region}'
    role = f'{iam}:role/{name}'
    profile = f'{iam}:instance-profile/{name}'
    boundary = f'{iam}:policy/{name}-boundary'
    request_tags = {'aws:RequestTag/Project': project, 'aws:RequestTag/ManagedBy': MANAGER}
    resource_tags = {'ec2:ResourceTag/Project': project, 'ec2:ResourceTag/ManagedBy': MANAGER}
    ssm_tags = {'ssm:resourceTag/Project': project, 'ssm:resourceTag/ManagedBy': MANAGER}
    runtime = instance_policy(bucket, region, account, parameter or f'/{project}/geodair-api-key')['Statement']
    # The boundary bounds every inline/attached policy that the provisioning role
    # can install on the instance role. No IAM, EC2 management or S3 deletion.
    runtime += [statement([
        'ssm:DescribeAssociation', 'ssm:GetDeployablePatchSnapshotForInstance', 'ssm:GetDocument',
        'ssm:DescribeDocument', 'ssm:GetManifest', 'ssm:ListAssociations', 'ssm:ListInstanceAssociations',
        'ssm:PutInventory', 'ssm:PutComplianceItems', 'ssm:PutConfigurePackageResult',
        'ssm:UpdateAssociationStatus', 'ssm:UpdateInstanceAssociationStatus', 'ssm:UpdateInstanceInformation',
        'ssmmessages:CreateControlChannel', 'ssmmessages:CreateDataChannel',
        'ssmmessages:OpenControlChannel', 'ssmmessages:OpenDataChannel',
        'ec2messages:AcknowledgeMessage', 'ec2messages:DeleteMessage', 'ec2messages:FailMessage',
        'ec2messages:GetEndpoint', 'ec2messages:GetMessages', 'ec2messages:SendReply',
    ], '*', {'StringEquals': {'aws:RequestedRegion': region}})]
    operational = [
        statement(['ec2:DescribeInstances', 'ssm:DescribeInstanceInformation', 'ssm:GetCommandInvocation',
                   'ssm:CancelCommand'], '*', {'StringEquals': {'aws:RequestedRegion': region}}),
        statement(['ssm:SendCommand'], f'{ssm}::document/AWS-RunShellScript'),
        statement(['ssm:SendCommand'], f'{ec2}:instance/*', {'StringEquals': ssm_tags}),
    ]
    bootstrap = [
        statement(['ec2:Describe*'], '*', {'StringEquals': {'aws:RequestedRegion': region}}),
        statement(['ssm:GetParameter'], f'{ssm}::parameter/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64'),
        statement(['s3:CreateBucket'], f'arn:aws:s3:::{bucket}',
                  {'Null': {'s3:LocationConstraint': 'true'}} if region == 'us-east-1' else
                  {'StringEquals': {'s3:LocationConstraint': region}}),
        statement(['s3:ListBucket', 's3:GetBucketLocation', 's3:GetEncryptionConfiguration',
                   's3:PutEncryptionConfiguration', 's3:PutBucketPublicAccessBlock'], f'arn:aws:s3:::{bucket}'),
        statement(['s3:GetObject', 's3:PutObject'], [f'arn:aws:s3:::{bucket}/{p}' for p in PREFIXES]),
        statement(['iam:CreateRole'], role, {'StringEquals': {'iam:PermissionsBoundary': boundary, **request_tags}}),
        statement(['iam:CreateInstanceProfile'], profile, {'StringEquals': request_tags}),
        statement(['iam:TagRole', 'iam:TagInstanceProfile'], [role, profile], {'StringEquals': request_tags}),
        statement(['iam:GetRole', 'iam:GetInstanceProfile'], [role, profile]),
        statement(['iam:UpdateAssumeRolePolicy', 'iam:PutRolePolicy', 'iam:DeleteRolePolicy', 'iam:DeleteRole'],
                  role, {'StringEquals': {'aws:ResourceTag/Project': project, 'aws:ResourceTag/ManagedBy': MANAGER}}),
        statement(['iam:AttachRolePolicy', 'iam:DetachRolePolicy'], role,
                  {'ArnEquals': {'iam:PolicyARN': SSM_CORE},
                   'StringEquals': {'aws:ResourceTag/Project': project, 'aws:ResourceTag/ManagedBy': MANAGER}}),
        statement(['iam:AddRoleToInstanceProfile', 'iam:RemoveRoleFromInstanceProfile', 'iam:DeleteInstanceProfile'],
                  profile, {'StringEquals': {'aws:ResourceTag/Project': project, 'aws:ResourceTag/ManagedBy': MANAGER}}),
        statement(['iam:PassRole'], role, {'StringEquals': {'iam:PassedToService': 'ec2.amazonaws.com'}}),
    ]
    created = {'CreateVpc': 'vpc', 'CreateSubnet': 'subnet', 'CreateInternetGateway': 'internet-gateway',
               'CreateRouteTable': 'route-table', 'CreateSecurityGroup': 'security-group'}
    for action, resource in created.items():
        bootstrap.append(statement([f'ec2:{action}'], f'{ec2}:{resource}/*', {'StringEquals': request_tags}))
    # Some create APIs additionally authorize their existing parent VPC.
    bootstrap.append(statement(['ec2:CreateSubnet', 'ec2:CreateRouteTable', 'ec2:CreateSecurityGroup'],
        f'{ec2}:vpc/*', {'StringEquals': resource_tags}))
    bootstrap += [
        statement(['ec2:CreateTags'], [f'{ec2}:{r}/*' for r in list(created.values()) + ['instance', 'volume', 'network-interface']],
                  {'StringEquals': {**request_tags, 'ec2:CreateAction': list(created) + ['RunInstances']}}),
        statement(['ec2:RunInstances'], f'{ec2}:instance/*',
                  {'StringEquals': {**request_tags, 'ec2:InstanceType': instance_type}}),
        statement(['ec2:RunInstances'], f'{ec2}:volume/*',
                  {'StringEquals': request_tags, 'NumericLessThanEquals': {'ec2:VolumeSize': '30'},
                   'Bool': {'ec2:Encrypted': 'true'}}),
        statement(['ec2:RunInstances'], f'{ec2}:network-interface/*', {'StringEquals': request_tags}),
        statement(['ec2:RunInstances'], [f'{ec2}:subnet/*', f'{ec2}:security-group/*'], {'StringEquals': resource_tags}),
        statement(['ec2:RunInstances'], f'arn:aws:ec2:{region}::image/ami-*', {'StringEquals': {'ec2:Owner': 'amazon'}}),
        statement(['ec2:ModifyVpcAttribute', 'ec2:AttachInternetGateway', 'ec2:DetachInternetGateway',
                   'ec2:CreateRoute', 'ec2:AssociateRouteTable', 'ec2:DisassociateRouteTable',
                   'ec2:AuthorizeSecurityGroupEgress', 'ec2:RevokeSecurityGroupEgress', 'ec2:AuthorizeSecurityGroupIngress', 'ec2:RevokeSecurityGroupIngress',
                   'ec2:DeleteVpc', 'ec2:DeleteSubnet', 'ec2:DeleteInternetGateway', 'ec2:DeleteRouteTable',
                   'ec2:DeleteSecurityGroup', 'ec2:TerminateInstances', 'ec2:StopInstances', 'ec2:StartInstances'],
                  [f'{ec2}:{r}/*' for r in list(created.values()) + ['instance']], {'StringEquals': resource_tags}),
    ]
    trust = {'Version': '2012-10-17', 'Statement': [{
        'Effect': 'Allow', 'Principal': {'Federated': f'{iam}:oidc-provider/token.actions.githubusercontent.com'},
        'Action': 'sts:AssumeRoleWithWebIdentity', 'Condition': {'StringEquals': {
            'token.actions.githubusercontent.com:aud': 'sts.amazonaws.com',
            'token.actions.githubusercontent.com:sub': subject,
        }},
    }]}
    access = [
        statement(['ssm:StartSession'], f'{ec2}:instance/*', {'StringEquals': ssm_tags}),
        statement(['ssm:StartSession'], f'{ssm}::document/AWS-StartPortForwardingSession'),
        statement(['ssm:ResumeSession', 'ssm:TerminateSession', 'ssmmessages:OpenDataChannel'],
                  f'{ssm}:{account}:session/*',
                  {'StringEquals': {'ssm:resourceTag/aws:ssmmessages:session-id': '${aws:userid}'}}),
        statement(['ssm:DescribeSessions', 'ssm:GetConnectionStatus', 'ec2:DescribeInstances'], '*',
                  {'StringEquals': {'aws:RequestedRegion': region}}),
    ]
    return {'trust': trust, 'instance-boundary': document(runtime),
            'infra-policy': document(bootstrap + operational), 'deploy-policy': document(operational),
            'viewer-policy': document(access),
            'pipeline-policy': instance_policy(bucket, region, account, parameter or f'/{project}/geodair-api-key')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--account', required=True)
    parser.add_argument('--bucket', required=True)
    parser.add_argument('--region', default='eu-west-3')
    parser.add_argument('--project', default='aifs-project')
    parser.add_argument('--instance-type', default='t3.small')
    parser.add_argument('--parameter', help='Custom Geodair SecureString path, matching aws_skeleton.py --parameter')
    parser.add_argument('--subject', required=True, help='Exact OIDC sub for the aws-skeleton GitHub environment; no wildcard')
    parser.add_argument('--output', type=Path, default=Path('/tmp/aifs-iam'))
    args = parser.parse_args()
    if not re.fullmatch(r'\d{12}', args.account) or '*' in args.subject or not args.subject.endswith(':environment:aws-skeleton'):
        parser.error('12 digit account and exact GitHub aws-skeleton environment subject required')
    args.output.mkdir(parents=True, exist_ok=True)
    for name, value in policies(args.account, args.region, args.project, args.bucket, args.subject, args.instance_type, args.parameter).items():
        (args.output / f'{name}.json').write_text(json.dumps(value, indent=2) + '\n')
    print(f'Local policies written to {args.output}. No AWS resource created.')


if __name__ == '__main__':
    main()
