# coffee-ai-pii-storage/app/services/pii_storage_service.py

import boto3
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
import redis.asyncio as redis

from app.config import settings

logger = logging.getLogger(__name__)

class PIIStorageService:
    """Сервис хранения ПДн с client-side шифрованием"""
    
    PII_FIELDS = ['first_name', 'last_name', 'phone', 'email', 'telegram_username']
    
    def __init__(self):
        self.s3_client = boto3.client(
            's3',
            endpoint_url=settings.SELECTEL_S3_ENDPOINT,
            aws_access_key_id=settings.SELECTEL_ACCESS_KEY,
            aws_secret_access_key=settings.SELECTEL_SECRET_KEY,
            region_name=settings.SELECTEL_REGION
        )
        self.redis_client: Optional[redis.Redis] = None
    
    async def initialize(self):
        redis_url = settings.REDIS_URL
        if settings.REDIS_PASSWORD:
            redis_url = redis_url.replace("redis://", f"redis://:{settings.REDIS_PASSWORD}@")
        
        self.redis_client = await redis.from_url(redis_url, decode_responses=False)
        await self.redis_client.ping()
        logger.info("✅ Redis подключен")
    
    async def _get_encryption_key(self, tenant_id: str) -> bytes:
        redis_key = f"pii:key:{tenant_id}"
        key_bytes = await self.redis_client.get(redis_key)
        
        if key_bytes:
            return key_bytes
        
        encryption_key = AESGCM.generate_key(bit_length=256)
        await self.redis_client.set(redis_key, encryption_key, ex=86400)
        
        logger.info(f"✅ Новый ключ для {tenant_id}")
        return encryption_key
    
    def _encrypt_data(self, data: Dict[str, Any], key: bytes) -> bytes:
        json_data = json.dumps(data, ensure_ascii=False).encode('utf-8')
        aesgcm = AESGCM(key)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, json_data, None)
        return nonce + ciphertext
    
    def _decrypt_data(self, encrypted_bytes: bytes, key: bytes) -> Dict[str, Any]:
        nonce = encrypted_bytes[:12]
        ciphertext = encrypted_bytes[12:]
        aesgcm = AESGCM(key)
        plaintext = aesgcm.decrypt(nonce, ciphertext, None)
        return json.loads(plaintext.decode('utf-8'))
    
    async def store_customer_pii(self, tenant_id: str, customer_id: str, pii_data: Dict[str, Any]) -> bool:
        try:
            bucket_name = f"tenant-{tenant_id}-pii"
            
            try:
                self.s3_client.head_bucket(Bucket=bucket_name)
            except:
                self.s3_client.create_bucket(
                    Bucket=bucket_name,
                    CreateBucketConfiguration={'LocationConstraint': settings.SELECTEL_REGION}
                )
                self.s3_client.put_public_access_block(
                    Bucket=bucket_name,
                    PublicAccessBlockConfiguration={
                        'BlockPublicAcls': True,
                        'IgnorePublicAcls': True,
                        'BlockPublicPolicy': True,
                        'RestrictPublicBuckets': True
                    }
                )
            
            encryption_key = await self._get_encryption_key(tenant_id)
            filtered_pii = {k: v for k, v in pii_data.items() if k in self.PII_FIELDS and v}
            filtered_pii['_metadata'] = {'created_at': datetime.utcnow().isoformat()}
            
            encrypted_bytes = self._encrypt_data(filtered_pii, encryption_key)
            
            self.s3_client.put_object(
                Bucket=bucket_name,
                Key=f"customers/{customer_id}.enc",
                Body=encrypted_bytes,
                ServerSideEncryption='AES256'
            )
            
            await self._audit_log(tenant_id, 'store_pii', customer_id)
            
            logger.info(f"✅ ПДн сохранены: {customer_id}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка сохранения: {e}")
            raise
    
    async def retrieve_customer_pii(self, tenant_id: str, customer_id: str) -> Optional[Dict[str, Any]]:
        try:
            bucket_name = f"tenant-{tenant_id}-pii"
            
            response = self.s3_client.get_object(
                Bucket=bucket_name,
                Key=f"customers/{customer_id}.enc"
            )
            
            encrypted_bytes = response['Body'].read()
            encryption_key = await self._get_encryption_key(tenant_id)
            pii_data = self._decrypt_data(encrypted_bytes, encryption_key)
            pii_data.pop('_metadata', None)
            
            await self._audit_log(tenant_id, 'retrieve_pii', customer_id)
            
            return pii_data
        except self.s3_client.exceptions.NoSuchKey:
            return None
        except Exception as e:
            logger.error(f"Ошибка получения: {e}")
            raise
    
    async def delete_customer_pii(self, tenant_id: str, customer_id: str, reason: str) -> bool:
        try:
            bucket_name = f"tenant-{tenant_id}-pii"
            
            self.s3_client.delete_object(
                Bucket=bucket_name,
                Key=f"customers/{customer_id}.enc"
            )
            
            await self._audit_log(tenant_id, 'delete_pii', customer_id, {'reason': reason})
            
            logger.info(f"✅ ПДн удалены: {customer_id}, причина: {reason}")
            return True
        except Exception as e:
            logger.error(f"Ошибка удаления: {e}")
            raise
    
    async def _audit_log(self, tenant_id: str, action: str, customer_id: str, details: dict = None):
        try:
            log_entry = {
                'timestamp': datetime.utcnow().isoformat(),
                'tenant_id': tenant_id,
                'action': action,
                'customer_id': customer_id,
                'details': details or {}
            }
            
            date_prefix = datetime.utcnow().strftime("%Y/%m/%d")
            timestamp = datetime.utcnow().strftime("%H-%M-%S-%f")
            
            self.s3_client.put_object(
                Bucket="coffee-ai-audit-logs",
                Key=f"{date_prefix}/{tenant_id}/{timestamp}.json",
                Body=json.dumps(log_entry, ensure_ascii=False).encode('utf-8'),
                ContentType='application/json'
            )
        except Exception as e:
            logger.error(f"❌ Ошибка audit log: {e}")

pii_storage_service = PIIStorageService()
