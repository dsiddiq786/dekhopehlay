from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "AR Menu QR"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/armenu"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # JWT
    JWT_SECRET_KEY: str = "your-super-secret-jwt-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # 24 hours
    
    # S3 / MinIO
    S3_ENDPOINT_URL: Optional[str] = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "armenu"
    S3_REGION: str = "us-east-1"
    S3_PUBLIC_URL: Optional[str] = None  # For CDN or public URL override
    
    # 3D Model Generation APIs
    MESHY_API_KEY: Optional[str] = None  # Get from https://www.meshy.ai/
    TRIPO_API_KEY: Optional[str] = None  # Get from https://www.tripo3d.ai/
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE: int = 60
    
    # Analytics
    IP_HASH_SALT: str = "change-this-salt-in-production"
    
    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
