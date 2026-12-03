"""Accès S3 partagé ; aucune connexion au seul import du module."""
import io
import json
import os
from functools import lru_cache

import boto3
import pandas as pd
from botocore.config import Config
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv()
REGION = os.getenv("AWS_DEFAULT_REGION", "eu-west-3")


class S3Store:
    def __init__(self, client=None, bucket=None):
        self.client = client if client is not None else boto3.client("s3", region_name=REGION,
            config=Config(connect_timeout=5, read_timeout=20, retries={"mode": "standard", "max_attempts": 2}))
        self.bucket = bucket or os.getenv("AIR_QUALITY_BUCKET")
        if not self.bucket:
            account = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
            self.bucket = f"jedha-air-quality-{account}"

    def list_files(self, prefix):
        return sorted(obj["Key"] for page in self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=prefix) for obj in page.get("Contents", []) if not obj["Key"].endswith("/"))

    def read_bytes(self, key):
        with self.client.get_object(Bucket=self.bucket, Key=key)["Body"] as body:
            return body.read()

    def read_json(self, key):
        return json.loads(self.read_bytes(key))

    def optional_json(self, key):
        try:
            return self.read_json(key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] in ("NoSuchKey", "404", "NotFound"):
                return None
            raise

    def read_csv(self, key, **kwargs):
        if key.endswith(".gz"):
            kwargs.setdefault("compression", "gzip")
        return pd.read_csv(io.BytesIO(self.read_bytes(key)), **kwargs)

    def write_bytes(self, key, body, content_type="application/octet-stream"):
        self.client.put_object(Bucket=self.bucket, Key=key, Body=body, ContentType=content_type)

    def write_csv(self, df, key):
        self.write_bytes(key, df.to_csv(index=False).encode(), "text/csv")

    def write_json(self, data, key):
        self.write_bytes(key, json.dumps(data, indent=2, default=str).encode(), "application/json")


@lru_cache(maxsize=1)
def get_store():
    return S3Store()


def __getattr__(name):
    # Compatibilité des anciens scripts qui importent BUCKET_NAME ou s3.
    if name == "BUCKET_NAME":
        return get_store().bucket
    if name == "s3":
        return get_store().client
    raise AttributeError(name)


def list_files(prefix):
    return get_store().list_files(prefix)


def read_csv(key, **kwargs):
    return get_store().read_csv(key, **kwargs)


def write_csv(df, key):
    get_store().write_csv(df, key)
    print(f"[OK] {key} | {len(df):,} rows")


def write_json(data, key):
    get_store().write_json(data, key)
    print(f"[OK] {key}")
