import boto3
from botocore import UNSIGNED
from botocore.config import Config

bucket = "first-street-climate-risk-statistics-for-noncommercial-use"

s3 = boto3.client(
    "s3",
    region_name="us-west-2",
    config=Config(signature_version=UNSIGNED),
)

response = s3.list_objects_v2(
    Bucket=bucket,
    Delimiter="/",
)

print(response)