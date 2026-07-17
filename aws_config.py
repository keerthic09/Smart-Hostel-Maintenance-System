import boto3

# S3 Client
s3 = boto3.client(
    "s3",
    region_name="us-east-1"
)

# Bucket Name
BUCKET_NAME = "smart-hostel-images-keerthi-2026"