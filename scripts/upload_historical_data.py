
from pathlib import Path
import boto3
import hashlib
import os
import argparse
from botocore.exceptions import ClientError

parser = argparse.ArgumentParser(description='Bootstrap raw S3 history from Git LFS checkout')
parser.add_argument('--data-dir', type=Path, default=Path(__file__).resolve().parents[1] / 'data')
args = parser.parse_args()
REGION = os.getenv('AWS_DEFAULT_REGION', 'eu-west-3')
BUCKET_NAME = os.environ['AIR_QUALITY_BUCKET']
s3 = boto3.client('s3', region_name=REGION)
ROOT = args.data_dir.parent

sources = {
    "geodair": args.data_dir / "raw" / "geodair",
    "meteofrance": args.data_dir / "raw" / "meteofrance",
}

uploaded = 0
skipped = 0
total_bytes = 0


def file_hash(path):
    digest = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


for source, directory in sources.items():

    if not directory.is_dir():
        raise FileNotFoundError(directory)

    print(f"\n--- {source.upper()} ---")

    files = [
        p for p in directory.iterdir()
        if p.is_file()
        and p.name.lower().endswith((".csv", ".csv.gz"))
    ]

    if not files:
        raise RuntimeError(f"No historical files in {directory}")

    for path in sorted(files):

        # Detect Git LFS pointers
        with path.open("rb") as f:
            if f.read(100).startswith(
                b"version https://git-lfs.github.com/spec/v1"
            ):
                raise RuntimeError(f"Git LFS pointer: {path}")

        key = f"raw/{source}/{path.name}"
        size = path.stat().st_size
        checksum = file_hash(path)

        try:
            remote = s3.head_object(
                Bucket=BUCKET_NAME,
                Key=key
            )

            if (
                remote["ContentLength"] == size
                and remote.get("Metadata", {}).get("sha256") == checksum
            ):
                print(f"[SKIP] {path.name}")
                skipped += 1
                continue

        except ClientError as error:
            if error.response["Error"]["Code"] not in (
                "404", "NoSuchKey", "NotFound"
            ):
                raise

        print(f"[UPLOAD] {path.name} ({size / 1024**2:.2f} MB)")

        s3.upload_file(
            str(path),
            BUCKET_NAME,
            key,
            ExtraArgs={
                "Metadata": {"sha256": checksum}
            }
        )

        remote = s3.head_object(
            Bucket=BUCKET_NAME,
            Key=key
        )

        if remote["ContentLength"] != size:
            raise RuntimeError(f"Size mismatch: {key}")

        uploaded += 1
        total_bytes += size

        print(f"[OK] s3://{BUCKET_NAME}/{key}")

print("\n--- UPLOAD SUMMARY ---")
print(f"Uploaded: {uploaded}")
print(f"Skipped: {skipped}")
print(f"Transferred: {total_bytes / 1024**2:.2f} MB")
print("Historical data upload completed.")
