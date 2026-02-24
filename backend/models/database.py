"""
SQLAlchemy database models for IntelliKnow KMS
"""
from sqlalchemy import create_engine, Column, String, DateTime, Integer, Float, Boolean, Text, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from typing import Optional, List
import uuid

from core.config import settings

Base = declarative_base()


def generate_uuid() -> str:
    """Generate a unique UUID string"""
    return str(uuid.uuid4())


class Document(Base):
    """Document model for knowledge base"""
    __tablename__ = "documents"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    file_type = Column(String, nullable=False)
    content_text = Column(Text, nullable=True)
    status = Column(String, default="pending")  # pending, processing, completed, error
    error_message = Column(Text, nullable=True)
    intent_space_id = Column(String, ForeignKey("intent_spaces.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    chunk_count = Column(Integer, default=0)
    
    # Relationships
    intent_space = relationship("IntentSpace", back_populates="documents")
    query_logs = relationship("QueryLog", back_populates="document")


class IntentSpace(Base):
    """Intent space model for query classification"""
    __tablename__ = "intent_spaces"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False, unique=True)
    description = Column(Text, nullable=True)
    keywords = Column(JSON, default=list)  # Keywords to improve classification
    confidence_threshold = Column(Float, default=0.7)
    is_default = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Statistics
    total_queries = Column(Integer, default=0)
    successful_classifications = Column(Integer, default=0)
    
    # Relationships
    documents = relationship("Document", back_populates="intent_space")
    query_logs = relationship("QueryLog", back_populates="intent_space")


class QueryLog(Base):
    """Query log model for analytics"""
    __tablename__ = "query_logs"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    query_text = Column(Text, nullable=False)
    source = Column(String, nullable=False)  # telegram, teams, web, api
    user_id = Column(String, nullable=True)
    
    # Classification results
    intent_space_id = Column(String, ForeignKey("intent_spaces.id"), nullable=True)
    classification_confidence = Column(Float, nullable=True)
    classification_method = Column(String, default="ai")  # ai, keyword, fallback
    
    # Response
    response_text = Column(Text, nullable=True)
    response_time_ms = Column(Integer, nullable=True)
    status = Column(String, default="pending")  # pending, success, error
    error_message = Column(Text, nullable=True)
    
    # Retrieved documents
    retrieved_document_ids = Column(JSON, default=list)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    session_id = Column(String, nullable=True)
    
    # Relationships
    intent_space = relationship("IntentSpace", back_populates="query_logs")


class FrontendIntegration(Base):
    """Frontend integration configuration"""
    __tablename__ = "frontend_integrations"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    name = Column(String, nullable=False)  # telegram, teams, whatsapp
    display_name = Column(String, nullable=False)
    is_connected = Column(Boolean, default=False)
    is_enabled = Column(Boolean, default=True)
    
    # Configuration (encrypted in production)
    config = Column(JSON, default=dict)
    
    # Status
    last_connected_at = Column(DateTime, nullable=True)
    last_error_at = Column(DateTime, nullable=True)
    last_error_message = Column(Text, nullable=True)
    
    # Statistics
    total_messages = Column(Integer, default=0)
    successful_responses = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AnalyticsDaily(Base):
    """Daily analytics aggregation"""
    __tablename__ = "analytics_daily"
    
    id = Column(String, primary_key=True, default=generate_uuid)
    date = Column(String, nullable=False, unique=True)  # YYYY-MM-DD
    
    # Query metrics
    total_queries = Column(Integer, default=0)
    successful_queries = Column(Integer, default=0)
    failed_queries = Column(Integer, default=0)
    avg_response_time_ms = Column(Integer, default=0)
    
    # Classification metrics
    avg_confidence_score = Column(Float, default=0.0)
    fallback_count = Column(Integer, default=0)
    
    # Source breakdown
    source_breakdown = Column(JSON, default=dict)
    intent_breakdown = Column(JSON, default=dict)
    
    # Document metrics
    documents_uploaded = Column(Integer, default=0)
    documents_processed = Column(Integer, default=0)


# Database engine and session
def get_engine():
    """Get SQLAlchemy engine"""
    return create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
    )


def get_session_factory():
    """Get session factory"""
    return sessionmaker(autocommit=False, autoflush=False, bind=get_engine())


def init_database():
    """Initialize database tables"""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


# Dependency for FastAPI
def get_db():
    """Get database session"""
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
