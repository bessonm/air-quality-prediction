
import boto3

REGION = "eu-west-3"

session = boto3.Session(region_name=REGION)
s3 = session.client("s3")

account_id = session.client("sts").get_caller_identity()["Account"]
BUCKET_NAME = f"jedha-air-quality-{account_id}"

# Create the S3 bucket
existing_buckets = [
    bucket["Name"]
    for bucket in s3.list_buckets()["Buckets"]
]

if BUCKET_NAME not in existing_buckets:
    s3.create_bucket(
        Bucket=BUCKET_NAME,
        CreateBucketConfiguration={
            "LocationConstraint": REGION
        }
    )
    print("[OK] Bucket created")
else:
    print("[OK] Bucket already exists")

# Block public access
s3.put_public_access_block(
    Bucket=BUCKET_NAME,
    PublicAccessBlockConfiguration={
        "BlockPublicAcls": True,
        "IgnorePublicAcls": True,
        "BlockPublicPolicy": True,
        "RestrictPublicBuckets": True
    }
)

# Enable server-side encryption
s3.put_bucket_encryption(
    Bucket=BUCKET_NAME,
    ServerSideEncryptionConfiguration={
        "Rules": [{
            "ApplyServerSideEncryptionByDefault": {
                "SSEAlgorithm": "AES256"
            }
        }]
    }
)

# Initialize Data Lake structure
prefixes = [
    "raw/geodair/",
    "raw/meteofrance/",
    "raw/openmeteo/",
    "staging/pollution/",
    "staging/weather_observed/",
    "staging/weather_forecast/",
    "curated/hourly/",
    "curated/daily/",
    "curated/inference/",
    "metadata/",
    "artifacts/",
    "predictions/",
    "logs/"
]

for prefix in prefixes:
    s3.put_object(
        Bucket=BUCKET_NAME,
        Key=prefix,
        Body=b""
    )
    print(f"[OK] {prefix}")

print("\nData Lake initialized successfully.")
print(f"Bucket: {BUCKET_NAME}")
print(f"Region: {REGION}")
