
import boto3
import pandas as pd
import io
import json
import os

REGION = os.getenv("AWS_DEFAULT_REGION", "eu-west-3")

session = boto3.Session(region_name=REGION)
s3 = session.client("s3")

BUCKET_NAME = os.getenv("AIR_QUALITY_BUCKET")

if not BUCKET_NAME:
    account_id = session.client("sts").get_caller_identity()["Account"]
    BUCKET_NAME = f"jedha-air-quality-{account_id}"


def list_files(prefix):
    paginator = s3.get_paginator("list_objects_v2")
    return sorted(
        obj["Key"]
        for page in paginator.paginate(
            Bucket=BUCKET_NAME,
            Prefix=prefix
        )
        for obj in page.get("Contents", [])
        if not obj["Key"].endswith("/")
    )


def read_csv(key, **kwargs):
    response = s3.get_object(
        Bucket=BUCKET_NAME,
        Key=key
    )

    with response["Body"] as body:
        buffer = io.BytesIO(body.read())

    if key.endswith(".gz"):
        kwargs.setdefault("compression", "gzip")

    return pd.read_csv(buffer, **kwargs)


def write_csv(df, key):
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)

    s3.put_object(
        Bucket=BUCKET_NAME,
        Key=key,
        Body=buffer.getvalue().encode("utf-8"),
        ContentType="text/csv"
    )

    print(f"[OK] {key} | {len(df):,} rows")


def write_json(data, key):
    s3.put_object(
        Bucket=BUCKET_NAME,
        Key=key,
        Body=json.dumps(
            data,
            indent=2,
            default=str
        ).encode("utf-8"),
        ContentType="application/json"
    )

    print(f"[OK] {key}")
