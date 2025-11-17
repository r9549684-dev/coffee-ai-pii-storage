# coffee-ai-pii-storage/scripts/init_selectel_s3.py

import boto3
import os
from dotenv import load_dotenv

load_dotenv()

s3 = boto3.client(
    's3',
    endpoint_url=os.getenv("SELECTEL_S3_ENDPOINT"),
    aws_access_key_id=os.getenv("SELECTEL_ACCESS_KEY"),
    aws_secret_access_key=os.getenv("SELECTEL_SECRET_KEY"),
    region_name=os.getenv("SELECTEL_REGION", "ru-1")
)

print("🚀 Инициализация Selectel S3...")

bucket_name = "coffee-ai-audit-logs"

try:
    s3.head_bucket(Bucket=bucket_name)
    print(f"✅ Bucket {bucket_name} существует")
except:
    print(f"📦 Создаем bucket {bucket_name}...")
    s3.create_bucket(
        Bucket=bucket_name,
        CreateBucketConfiguration={'LocationConstraint': 'ru-1'}
    )
    
    s3.put_bucket_lifecycle_configuration(
        Bucket=bucket_name,
        LifecycleConfiguration={
            'Rules': [{
                'ID': 'DeleteOldLogs',
                'Status': 'Enabled',
                'Expiration': {'Days': 1825},
                'Filter': {'Prefix': ''}
            }]
        }
    )
    
    s3.put_public_access_block(
        Bucket=bucket_name,
        PublicAccessBlockConfiguration={
            'BlockPublicAcls': True,
            'IgnorePublicAcls': True,
            'BlockPublicPolicy': True,
            'RestrictPublicBuckets': True
        }
    )
    
    print(f"✅ Bucket {bucket_name} создан")

print("\n✅ Инициализация завершена")
