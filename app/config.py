# coffee-ai-pii-storage/app/config.py

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    SELECTEL_ACCESS_KEY: str
    SELECTEL_SECRET_KEY: str
    SELECTEL_S3_ENDPOINT: str = "https://s3.ru-1.storage.selcloud.ru"
    SELECTEL_REGION: str = "ru-1"
    
    DATABASE_URL: str
    
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_PASSWORD: str = ""
    
    API_KEY: str
    
    MAX_PII_SIZE_PER_TENANT_MB: int = 10
    
    class Config:
        env_file = ".env"

settings = Settings()
