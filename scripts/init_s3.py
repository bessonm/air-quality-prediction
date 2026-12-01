"""Initialize an explicitly selected Data Lake; importing this module never calls AWS."""
import argparse
import os

import boto3
from botocore.exceptions import ClientError

PREFIXES = (
    'raw/geodair/', 'raw/meteofrance/', 'raw/openmeteo/',
    'staging/pollution/', 'staging/weather_observed/', 'staging/weather_forecast/',
    'curated/hourly/', 'curated/daily/', 'curated/inference/',
    'metadata/', 'artifacts/', 'predictions/', 'logs/',
)


def initialize_bucket(session, bucket, *, create=False):
    """Reuse a bucket owned by this account. Never delete or overwrite data objects."""
    s3 = session.client('s3')
    owner = session.client('sts').get_caller_identity()['Account']
    expected = {'Bucket': bucket, 'ExpectedBucketOwner': owner}
    try:
        s3.head_bucket(**expected)
    except ClientError as error:
        if error.response['Error']['Code'] not in ('404', 'NoSuchBucket', 'NotFound') or not create:
            raise
        request = {'Bucket': bucket}
        if session.region_name != 'us-east-1':
            request['CreateBucketConfiguration'] = {'LocationConstraint': session.region_name}
        s3.create_bucket(**request)
    region = s3.get_bucket_location(**expected).get('LocationConstraint') or 'us-east-1'
    if region != session.region_name:
        raise ValueError(f'Bucket region {region} differs from requested region {session.region_name}')
    s3.put_public_access_block(**expected, PublicAccessBlockConfiguration={
        'BlockPublicAcls': True, 'IgnorePublicAcls': True,
        'BlockPublicPolicy': True, 'RestrictPublicBuckets': True,
    })
    # Preserve a pre-existing KMS configuration instead of silently replacing it.
    try:
        encryption = s3.get_bucket_encryption(**expected)
    except ClientError as error:
        if error.response['Error']['Code'] != 'ServerSideEncryptionConfigurationNotFoundError':
            raise
        encryption = {'ServerSideEncryptionConfiguration': {'Rules': [
            {'ApplyServerSideEncryptionByDefault': {'SSEAlgorithm': 'AES256'}}]}}
        s3.put_bucket_encryption(**expected, **encryption)
    rules = encryption['ServerSideEncryptionConfiguration']['Rules']
    if not rules:
        raise ValueError('Bucket encryption configuration must be reviewed')
    for prefix in PREFIXES:
        try:
            s3.head_object(**expected, Key=prefix)
        except ClientError as error:
            if error.response['Error']['Code'] not in ('404', 'NoSuchKey', 'NotFound'):
                raise
            s3.put_object(**expected, Key=prefix, Body=b'')
    return bucket


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--region', default=os.getenv('AWS_DEFAULT_REGION', 'eu-west-3'))
    parser.add_argument('--bucket', default=os.getenv('AIR_QUALITY_BUCKET'), required=not os.getenv('AIR_QUALITY_BUCKET'))
    parser.add_argument('--create-bucket', action='store_true', help='Explicitly allow creation if absent')
    parser.add_argument('--apply', action='store_true', help='Authorize real AWS writes')
    args = parser.parse_args()
    if not args.apply:
        print(f'PLAN ONLY: initialize private S3 bucket {args.bucket} in {args.region}; create={args.create_bucket}')
        return
    initialize_bucket(boto3.Session(region_name=args.region), args.bucket, create=args.create_bucket)
    print(f'Data Lake initialized: s3://{args.bucket} (data preserved)')


if __name__ == '__main__':
    main()
