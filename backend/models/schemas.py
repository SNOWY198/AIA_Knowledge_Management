"""
Pydantic schemas for API requests and responses
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ============== Enums ==============

class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"


class QueryStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    ERROR = "error"


class IntegrationType(str, Enum):
    TELEGRAM = "telegram"
    TEAMS = "teams"
    WHATSAPP = "whatsapp"
    WEB = "web"


# ============== Document Schemas ==============

class DocumentBase(BaseModel):
    name: str
    intent_space_id: Optional[str] = None


class DocumentCreate(DocumentBase):
    pass


class DocumentUpdate(BaseModel):
    name: Optional[str] = None
    intent_space_id: Optional[str] = None


class DocumentResponse(DocumentBase):
    id: str
    filename: str
    file_size: int
    file_type: str
    status: DocumentStatus
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    chunk_count: int = 0
    
    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    total: int
    items: List[DocumentResponse]


# ============== Intent Space Schemas ==============

class IntentSpaceBase(BaseModel):
    name: str
    description: Optional[str] = None
    keywords: List[str] = []
    confidence_threshold: float = 0.7


class IntentSpaceCreate(IntentSpaceBase):
    pass


class IntentSpaceUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    keywords: Optional[List[str]] = None
    confidence_threshold: Optional[float] = None
    is_active: Optional[bool] = None


class IntentSpaceResponse(IntentSpaceBase):
    id: str
    is_default: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
    total_queries: int
    successful_classifications: int
    document_count: int = 0
    
    class Config:
        from_attributes = True


class IntentClassificationResult(BaseModel):
    intent_space_id: Optional[str]
    intent_space_name: Optional[str]
    confidence: float
    method: str  # ai, keyword, fallback


# ============== Query Schemas ==============

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    source: str = "web"
    user_id: Optional[str] = None
    session_id: Optional[str] = None


class QueryResponse(BaseModel):
    query: str
    response: str
    intent_classification: IntentClassificationResult
    sources: List[Dict[str, Any]] = []
    response_time_ms: int
    confidence_score: float


class QueryLogResponse(BaseModel):
    id: str
    query_text: str
    source: str
    user_id: Optional[str]
    intent_space_name: Optional[str]
    classification_confidence: Optional[float]
    classification_method: str
    response_text: Optional[str]
    response_time_ms: Optional[int]
    status: QueryStatus
    created_at: datetime
    
    class Config:
        from_attributes = True


class QueryLogListResponse(BaseModel):
    total: int
    items: List[QueryLogResponse]


# ============== Frontend Integration Schemas ==============

class FrontendIntegrationBase(BaseModel):
    name: str
    display_name: str
    is_enabled: bool = True


class FrontendIntegrationConfig(BaseModel):
    # Telegram
    bot_token: Optional[str] = None
    webhook_url: Optional[str] = None
    
    # Teams
    app_id: Optional[str] = None
    app_password: Optional[str] = None
    
    # Common
    api_key: Optional[str] = None
    api_secret: Optional[str] = None


class FrontendIntegrationUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None


class FrontendIntegrationResponse(BaseModel):
    id: str
    name: str
    display_name: str
    is_connected: bool
    is_enabled: bool
    config: Dict[str, Any]
    last_connected_at: Optional[datetime]
    last_error_at: Optional[datetime]
    last_error_message: Optional[str]
    total_messages: int
    successful_responses: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class IntegrationTestRequest(BaseModel):
    message: str = "Hello, this is a test message from IntelliKnow KMS!"


class IntegrationTestResponse(BaseModel):
    success: bool
    message: str
    response_time_ms: int


# ============== Analytics Schemas ==============

class DashboardStats(BaseModel):
    total_documents: int
    total_queries_today: int
    total_queries_week: int
    avg_response_time_ms: int
    classification_accuracy: float
    active_integrations: int
    total_intent_spaces: int


class IntentStats(BaseModel):
    intent_name: str
    query_count: int
    avg_confidence: float
    percentage: float


class SourceStats(BaseModel):
    source: str
    query_count: int
    percentage: float


class AnalyticsResponse(BaseModel):
    dashboard: DashboardStats
    intent_distribution: List[IntentStats]
    source_distribution: List[SourceStats]
    recent_queries: List[QueryLogResponse]


class TimeSeriesData(BaseModel):
    date: str
    value: int


class AnalyticsTimeSeries(BaseModel):
    queries: List[TimeSeriesData]
    documents: List[TimeSeriesData]


# ============== System Schemas ==============

class SystemStatus(BaseModel):
    status: str
    version: str
    database_connected: bool
    vector_store_ready: bool
    ai_service_ready: bool
    active_integrations: List[str]


class HealthCheck(BaseModel):
    status: str
    timestamp: datetime
    uptime_seconds: int


# ============== Chat Message Schemas ==============

class ChatMessage(BaseModel):
    role: str  # user, assistant, system
    content: str
    timestamp: Optional[datetime] = None


class ChatSession(BaseModel):
    session_id: str
    messages: List[ChatMessage]
    created_at: datetime
    last_activity: datetime
