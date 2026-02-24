"""
Configuration settings for IntelliKnow KMS
"""
from pydantic_settings import BaseSettings
from typing import List, Optional
import os


class Settings(BaseSettings):
    """Application settings"""
    
    # App Settings
    APP_NAME: str = "IntelliKnow KMS"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = "sqlite:///./data/intelliknow.db"
    
    # Vector Database (FAISS)
    FAISS_INDEX_PATH: str = "./data/faiss_index"
    EMBEDDING_MODEL: str = "text-embedding-ada-002"
    VECTOR_DIMENSION: int = 1536
    
    # OpenAI
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-3.5-turbo"
    
    # Intent Classification
    INTENT_CONFIDENCE_THRESHOLD: float = 0.7
    DEFAULT_INTENT_SPACES: List[str] = ["人力资源", "法务", "财务"]
    
    # Telegram Bot
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_WEBHOOK_URL: Optional[str] = None
    
    # Microsoft Teams Bot
    TEAMS_APP_ID: Optional[str] = None
    TEAMS_APP_PASSWORD: Optional[str] = None
    
    # File Upload
    UPLOAD_DIR: str = "./data/uploads"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: List[str] = [".pdf", ".docx", ".doc", ".xlsx", ".xls", ".txt"]
    
    # Knowledge Retrieval
    TOP_K_RESULTS: int = 5
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()


# Ensure directories exist
def ensure_directories():
    """Create necessary directories if they don't exist"""
    dirs = [
        "./data",
        "./data/uploads",
        "./data/faiss_index",
        "./logs"
    ]
    for dir_path in dirs:
        os.makedirs(dir_path, exist_ok=True)
