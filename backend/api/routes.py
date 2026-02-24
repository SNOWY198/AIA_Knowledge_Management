"""
API Routes for IntelliKnow KMS
"""
import os
import logging
from typing import List, Optional
from datetime import datetime, timedelta
import time

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from models.database import get_db, Document, IntentSpace, QueryLog, FrontendIntegration, AnalyticsDaily
from models.schemas import *
from core.config import settings
from core.document_processor import document_processor
from core.vector_store import vector_store
from core.orchestrator import orchestrator
from services.telegram_service import telegram_service
from services.teams_service import teams_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix=settings.API_PREFIX)


# ============== System Routes ==============

@router.get("/health", response_model=HealthCheck)
async def health_check():
    """Health check endpoint"""
    return HealthCheck(
        status="healthy",
        timestamp=datetime.utcnow(),
        uptime_seconds=0  # Would track actual uptime in production
    )


@router.get("/status", response_model=SystemStatus)
async def system_status(db: Session = Depends(get_db)):
    """Get system status"""
    # Check database
    try:
        db.execute("SELECT 1")
        db_connected = True
    except:
        db_connected = False
    
    # Check vector store
    vector_ready = vector_store.get_total_vectors() >= 0
    
    # Check AI service
    ai_ready = settings.OPENAI_API_KEY is not None
    
    # Get active integrations
    active_integrations = db.query(FrontendIntegration).filter(
        FrontendIntegration.is_connected == True
    ).all()
    
    return SystemStatus(
        status="running",
        version=settings.APP_VERSION,
        database_connected=db_connected,
        vector_store_ready=vector_ready,
        ai_service_ready=ai_ready,
        active_integrations=[i.name for i in active_integrations]
    )


# ============== Document Routes ==============

@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    intent_space_id: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List documents with filtering"""
    query = db.query(Document)
    
    if status:
        query = query.filter(Document.status == status)
    
    if intent_space_id:
        query = query.filter(Document.intent_space_id == intent_space_id)
    
    if search:
        query = query.filter(Document.name.ilike(f"%{search}%"))
    
    total = query.count()
    documents = query.order_by(Document.created_at.desc()).offset(skip).limit(limit).all()
    
    return DocumentListResponse(
        total=total,
        items=[DocumentResponse.model_validate(doc) for doc in documents]
    )


@router.post("/documents/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
    intent_space_id: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """Upload and process a document"""
    # Validate file type
    ext = document_processor.get_file_extension(file.filename)
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type: {ext}. Allowed: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
    
    # Validate intent space if provided
    if intent_space_id:
        intent_space = db.query(IntentSpace).filter(IntentSpace.id == intent_space_id).first()
        if not intent_space:
            raise HTTPException(status_code=404, detail="Intent space not found")
    
    # Save file
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    file_path = os.path.join(settings.UPLOAD_DIR, f"{datetime.utcnow().timestamp()}_{file.filename}")
    
    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Create document record
    document = Document(
        name=name or file.filename,
        filename=file.filename,
        file_path=file_path,
        file_size=os.path.getsize(file_path),
        file_type=ext,
        status=DocumentStatus.PENDING,
        intent_space_id=intent_space_id
    )
    
    db.add(document)
    db.commit()
    db.refresh(document)
    
    # Process document in background
    background_tasks.add_task(process_document_task, document.id, file_path, db)
    
    return DocumentResponse.model_validate(document)


async def process_document_task(doc_id: str, file_path: str, db: Session):
    """Background task to process document"""
    try:
        # Get document
        document = db.query(Document).filter(Document.id == doc_id).first()
        if not document:
            return
        
        # Update status
        document.status = DocumentStatus.PROCESSING
        db.commit()
        
        # Process document
        result = document_processor.process_document(file_path)
        
        if result['success']:
            # Update document
            document.content_text = result['text']
            document.status = DocumentStatus.COMPLETED
            document.chunk_count = len(result['chunks'])
            db.commit()
            
            # Add to vector store
            vector_store.add_document(
                doc_id=doc_id,
                chunks=result['chunks'],
                metadata={
                    'name': document.name,
                    'filename': document.filename,
                    'file_type': document.file_type
                }
            )
            
            logger.info(f"Document {doc_id} processed successfully")
        else:
            document.status = DocumentStatus.ERROR
            document.error_message = result.get('error', 'Unknown error')
            db.commit()
            logger.error(f"Document {doc_id} processing failed: {result.get('error')}")
            
    except Exception as e:
        logger.error(f"Error in process_document_task: {e}")
        document = db.query(Document).filter(Document.id == doc_id).first()
        if document:
            document.status = DocumentStatus.ERROR
            document.error_message = str(e)
            db.commit()


@router.get("/documents/{doc_id}", response_model=DocumentResponse)
async def get_document(doc_id: str, db: Session = Depends(get_db)):
    """Get document details"""
    document = db.query(Document).filter(Document.id == doc_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentResponse.model_validate(document)


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, db: Session = Depends(get_db)):
    """Delete a document"""
    document = db.query(Document).filter(Document.id == doc_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Remove from vector store
    vector_store.remove_document(doc_id)
    
    # Remove file
    try:
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
    except Exception as e:
        logger.error(f"Error removing file: {e}")
    
    # Remove from database
    db.delete(document)
    db.commit()
    
    return {"message": "Document deleted successfully"}


@router.post("/documents/{doc_id}/reprocess")
async def reprocess_document(doc_id: str, background_tasks: BackgroundTasks, 
                             db: Session = Depends(get_db)):
    """Reprocess a document"""
    document = db.query(Document).filter(Document.id == doc_id).first()
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=400, detail="Document file not found")
    
    # Remove from vector store first
    vector_store.remove_document(doc_id)
    
    # Reprocess
    background_tasks.add_task(process_document_task, doc_id, document.file_path, db)
    
    return {"message": "Document reprocessing started"}


# ============== Intent Space Routes ==============

@router.get("/intent-spaces", response_model=List[IntentSpaceResponse])
async def list_intent_spaces(
    include_inactive: bool = False,
    db: Session = Depends(get_db)
):
    """List all intent spaces"""
    query = db.query(IntentSpace)
    if not include_inactive:
        query = query.filter(IntentSpace.is_active == True)
    
    spaces = query.order_by(IntentSpace.created_at.desc()).all()
    
    # Add document count
    result = []
    for space in spaces:
        doc_count = db.query(Document).filter(
            Document.intent_space_id == space.id,
            Document.status == DocumentStatus.COMPLETED
        ).count()
        
        space_data = IntentSpaceResponse.model_validate(space)
        space_data.document_count = doc_count
        result.append(space_data)
    
    return result


@router.post("/intent-spaces", response_model=IntentSpaceResponse)
async def create_intent_space(space_data: IntentSpaceCreate, db: Session = Depends(get_db)):
    """Create a new intent space"""
    # Check for duplicate name
    existing = db.query(IntentSpace).filter(IntentSpace.name == space_data.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Intent space with this name already exists")
    
    space = IntentSpace(**space_data.model_dump())
    db.add(space)
    db.commit()
    db.refresh(space)
    
    return IntentSpaceResponse.model_validate(space)


@router.get("/intent-spaces/{space_id}", response_model=IntentSpaceResponse)
async def get_intent_space(space_id: str, db: Session = Depends(get_db)):
    """Get intent space details"""
    space = db.query(IntentSpace).filter(IntentSpace.id == space_id).first()
    if not space:
        raise HTTPException(status_code=404, detail="Intent space not found")
    
    # Add document count
    doc_count = db.query(Document).filter(
        Document.intent_space_id == space_id,
        Document.status == DocumentStatus.COMPLETED
    ).count()
    
    response = IntentSpaceResponse.model_validate(space)
    response.document_count = doc_count
    return response


@router.put("/intent-spaces/{space_id}", response_model=IntentSpaceResponse)
async def update_intent_space(space_id: str, space_data: IntentSpaceUpdate, 
                              db: Session = Depends(get_db)):
    """Update an intent space"""
    space = db.query(IntentSpace).filter(IntentSpace.id == space_id).first()
    if not space:
        raise HTTPException(status_code=404, detail="Intent space not found")
    
    # Check for duplicate name
    if space_data.name and space_data.name != space.name:
        existing = db.query(IntentSpace).filter(IntentSpace.name == space_data.name).first()
        if existing:
            raise HTTPException(status_code=400, detail="Intent space with this name already exists")
    
    # Update fields
    update_data = space_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(space, field, value)
    
    space.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(space)
    
    return IntentSpaceResponse.model_validate(space)


@router.delete("/intent-spaces/{space_id}")
async def delete_intent_space(space_id: str, db: Session = Depends(get_db)):
    """Delete an intent space"""
    space = db.query(IntentSpace).filter(IntentSpace.id == space_id).first()
    if not space:
        raise HTTPException(status_code=404, detail="Intent space not found")
    
    if space.is_default:
        raise HTTPException(status_code=400, detail="Cannot delete default intent space")
    
    # Update associated documents
    db.query(Document).filter(Document.intent_space_id == space_id).update(
        {Document.intent_space_id: None}
    )
    
    db.delete(space)
    db.commit()
    
    return {"message": "Intent space deleted successfully"}


# ============== Query Routes ==============

@router.post("/query", response_model=QueryResponse)
async def process_query(query_request: QueryRequest, db: Session = Depends(get_db)):
    """Process a query and return response"""
    start_time = time.time()
    
    # Get active intent spaces
    intent_spaces = db.query(IntentSpace).filter(IntentSpace.is_active == True).all()
    spaces_data = [
        {
            'id': space.id,
            'name': space.name,
            'description': space.description,
            'keywords': space.keywords or []
        }
        for space in intent_spaces
    ]
    
    # Process query through orchestrator
    result = orchestrator.process_query(
        query=query_request.query,
        intent_spaces=spaces_data,
        source=query_request.source,
        user_id=query_request.user_id
    )
    
    response_time_ms = int((time.time() - start_time) * 1000)
    
    # Log query
    classification = result['intent_classification']
    query_log = QueryLog(
        query_text=query_request.query,
        source=query_request.source,
        user_id=query_request.user_id,
        intent_space_id=classification['intent_space_id'],
        classification_confidence=classification['confidence'],
        classification_method=classification['method'],
        response_text=result['response'],
        response_time_ms=response_time_ms,
        status=QueryStatus.SUCCESS,
        retrieved_document_ids=[s['doc_id'] for s in result['sources']],
        session_id=query_request.session_id
    )
    db.add(query_log)
    
    # Update intent space stats
    if classification['intent_space_id']:
        space = db.query(IntentSpace).filter(
            IntentSpace.id == classification['intent_space_id']
        ).first()
        if space:
            space.total_queries += 1
            if classification['confidence'] >= settings.INTENT_CONFIDENCE_THRESHOLD:
                space.successful_classifications += 1
    
    db.commit()
    
    return QueryResponse(
        query=result['query'],
        response=result['response'],
        intent_classification=IntentClassificationResult(**classification),
        sources=result['sources'],
        response_time_ms=response_time_ms,
        confidence_score=classification['confidence']
    )


@router.get("/query-logs", response_model=QueryLogListResponse)
async def list_query_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    source: Optional[str] = None,
    intent_space_id: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List query logs"""
    query = db.query(QueryLog)
    
    if source:
        query = query.filter(QueryLog.source == source)
    
    if intent_space_id:
        query = query.filter(QueryLog.intent_space_id == intent_space_id)
    
    if status:
        query = query.filter(QueryLog.status == status)
    
    total = query.count()
    logs = query.order_by(QueryLog.created_at.desc()).offset(skip).limit(limit).all()
    
    return QueryLogListResponse(
        total=total,
        items=[QueryLogResponse.model_validate(log) for log in logs]
    )


# ============== Frontend Integration Routes ==============

@router.get("/integrations", response_model=List[FrontendIntegrationResponse])
async def list_integrations(db: Session = Depends(get_db)):
    """List all frontend integrations"""
    integrations = db.query(FrontendIntegration).all()
    
    # Initialize default integrations if none exist
    if not integrations:
        default_integrations = [
            FrontendIntegration(
                name="telegram",
                display_name="Telegram",
                is_connected=False,
                config={}
            ),
            FrontendIntegration(
                name="teams",
                display_name="Microsoft Teams",
                is_connected=False,
                config={}
            ),
            FrontendIntegration(
                name="web",
                display_name="Web Interface",
                is_connected=True,
                config={}
            )
        ]
        
        for integration in default_integrations:
            db.add(integration)
        
        db.commit()
        integrations = db.query(FrontendIntegration).all()
    
    return [FrontendIntegrationResponse.model_validate(i) for i in integrations]


@router.get("/integrations/{integration_id}", response_model=FrontendIntegrationResponse)
async def get_integration(integration_id: str, db: Session = Depends(get_db)):
    """Get integration details"""
    integration = db.query(FrontendIntegration).filter(FrontendIntegration.id == integration_id).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    return FrontendIntegrationResponse.model_validate(integration)


@router.put("/integrations/{integration_id}", response_model=FrontendIntegrationResponse)
async def update_integration(
    integration_id: str, 
    update_data: FrontendIntegrationUpdate,
    db: Session = Depends(get_db)
):
    """Update integration configuration"""
    integration = db.query(FrontendIntegration).filter(FrontendIntegration.id == integration_id).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    
    # Update fields
    if update_data.is_enabled is not None:
        integration.is_enabled = update_data.is_enabled
    
    if update_data.config:
        # Merge config
        current_config = integration.config or {}
        current_config.update(update_data.config)
        integration.config = current_config
        
        # Try to connect if credentials provided
        if integration.name == "telegram":
            if update_data.config.get('bot_token'):
                settings.TELEGRAM_BOT_TOKEN = update_data.config['bot_token']
                test_result = await telegram_service.test_connection()
                integration.is_connected = test_result.get('success', False)
                
                if integration.is_connected:
                    integration.last_connected_at = datetime.utcnow()
                    await telegram_service.initialize()
        
        elif integration.name == "teams":
            if update_data.config.get('app_id') and update_data.config.get('app_password'):
                settings.TEAMS_APP_ID = update_data.config['app_id']
                settings.TEAMS_APP_PASSWORD = update_data.config['app_password']
                test_result = await teams_service.test_connection()
                integration.is_connected = test_result.get('success', False)
                
                if integration.is_connected:
                    integration.last_connected_at = datetime.utcnow()
                    teams_service.initialize()
    
    integration.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(integration)
    
    return FrontendIntegrationResponse.model_validate(integration)


@router.post("/integrations/{integration_id}/test")
async def test_integration(integration_id: str, db: Session = Depends(get_db)):
    """Test an integration"""
    integration = db.query(FrontendIntegration).filter(FrontendIntegration.id == integration_id).first()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    
    start_time = time.time()
    
    if integration.name == "telegram":
        result = await telegram_service.test_connection()
    elif integration.name == "teams":
        result = await teams_service.test_connection()
    else:
        result = {'success': True, 'message': 'Web interface is always available'}
    
    response_time_ms = int((time.time() - start_time) * 1000)
    
    # Update integration status
    if result.get('success'):
        integration.is_connected = True
        integration.last_connected_at = datetime.utcnow()
    else:
        integration.is_connected = False
        integration.last_error_at = datetime.utcnow()
        integration.last_error_message = result.get('error', 'Unknown error')
    
    db.commit()
    
    return IntegrationTestResponse(
        success=result.get('success', False),
        message=result.get('message', result.get('error', 'Test completed')),
        response_time_ms=response_time_ms
    )


# ============== Analytics Routes ==============

@router.get("/analytics/dashboard", response_model=AnalyticsResponse)
async def get_dashboard_analytics(db: Session = Depends(get_db)):
    """Get dashboard analytics"""
    today = datetime.utcnow().date()
    week_ago = today - timedelta(days=7)
    
    # Dashboard stats
    total_docs = db.query(Document).filter(Document.status == DocumentStatus.COMPLETED).count()
    total_queries_today = db.query(QueryLog).filter(
        QueryLog.created_at >= today
    ).count()
    total_queries_week = db.query(QueryLog).filter(
        QueryLog.created_at >= week_ago
    ).count()
    
    # Average response time
    avg_response = db.query(QueryLog).filter(
        QueryLog.response_time_ms.isnot(None)
    )
    avg_response_time = 0
    if avg_response.count() > 0:
        avg_response_time = int(
            sum(r.response_time_ms for r in avg_response if r.response_time_ms) / avg_response.count()
        )
    
    # Classification accuracy
    classified_queries = db.query(QueryLog).filter(
        QueryLog.classification_confidence.isnot(None)
    )
    accurate_classifications = classified_queries.filter(
        QueryLog.classification_confidence >= settings.INTENT_CONFIDENCE_THRESHOLD
    ).count()
    total_classified = classified_queries.count()
    accuracy = (accurate_classifications / total_classified * 100) if total_classified > 0 else 0
    
    # Active integrations
    active_integrations = db.query(FrontendIntegration).filter(
        FrontendIntegration.is_connected == True
    ).count()
    
    # Intent spaces count
    total_intent_spaces = db.query(IntentSpace).filter(IntentSpace.is_active == True).count()
    
    dashboard = DashboardStats(
        total_documents=total_docs,
        total_queries_today=total_queries_today,
        total_queries_week=total_queries_week,
        avg_response_time_ms=avg_response_time,
        classification_accuracy=round(accuracy, 1),
        active_integrations=active_integrations,
        total_intent_spaces=total_intent_spaces
    )
    
    # Intent distribution
    intent_stats = []
    spaces = db.query(IntentSpace).filter(IntentSpace.is_active == True).all()
    total_queries_all = db.query(QueryLog).count()
    
    for space in spaces:
        query_count = db.query(QueryLog).filter(QueryLog.intent_space_id == space.id).count()
        avg_conf = 0
        space_queries = db.query(QueryLog).filter(
            QueryLog.intent_space_id == space.id,
            QueryLog.classification_confidence.isnot(None)
        )
        if space_queries.count() > 0:
            avg_conf = sum(
                q.classification_confidence for q in space_queries if q.classification_confidence
            ) / space_queries.count()
        
        percentage = (query_count / total_queries_all * 100) if total_queries_all > 0 else 0
        
        intent_stats.append(IntentStats(
            intent_name=space.name,
            query_count=query_count,
            avg_confidence=round(avg_conf, 2),
            percentage=round(percentage, 1)
        ))
    
    # Source distribution
    source_stats = []
    sources = db.query(QueryLog.source).distinct().all()
    for (source,) in sources:
        count = db.query(QueryLog).filter(QueryLog.source == source).count()
        percentage = (count / total_queries_all * 100) if total_queries_all > 0 else 0
        source_stats.append(SourceStats(
            source=source,
            query_count=count,
            percentage=round(percentage, 1)
        ))
    
    # Recent queries
    recent_queries = db.query(QueryLog).order_by(
        QueryLog.created_at.desc()
    ).limit(10).all()
    
    return AnalyticsResponse(
        dashboard=dashboard,
        intent_distribution=intent_stats,
        source_distribution=source_stats,
        recent_queries=[QueryLogResponse.model_validate(q) for q in recent_queries]
    )


@router.get("/analytics/time-series")
async def get_time_series_analytics(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """Get time series analytics data"""
    from_date = datetime.utcnow().date() - timedelta(days=days)
    
    # Query counts by date
    query_data = []
    document_data = []
    
    for i in range(days):
        date = from_date + timedelta(days=i)
        date_str = date.strftime('%Y-%m-%d')
        
        # Query count
        query_count = db.query(QueryLog).filter(
            QueryLog.created_at >= date,
            QueryLog.created_at < date + timedelta(days=1)
        ).count()
        query_data.append(TimeSeriesData(date=date_str, value=query_count))
        
        # Document count
        doc_count = db.query(Document).filter(
            Document.created_at >= date,
            Document.created_at < date + timedelta(days=1)
        ).count()
        document_data.append(TimeSeriesData(date=date_str, value=doc_count))
    
    return AnalyticsTimeSeries(
        queries=query_data,
        documents=document_data
    )


# ============== Webhook Routes ==============

@router.post("/webhook/telegram")
async def telegram_webhook(update: dict, db: Session = Depends(get_db)):
    """Handle Telegram webhook updates"""
    if not telegram_service.application:
        raise HTTPException(status_code=503, detail="Telegram service not initialized")
    
    try:
        await telegram_service.process_update(update)
        return {"status": "processed"}
    except Exception as e:
        logger.error(f"Error processing Telegram webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/webhook/teams")
async def teams_webhook(
    activity: dict,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
):
    """Handle Teams webhook activities"""
    if not teams_service.adapter:
        raise HTTPException(status_code=503, detail="Teams service not initialized")
    
    try:
        result = await teams_service.process_activity(activity, authorization or "")
        return result
    except Exception as e:
        logger.error(f"Error processing Teams webhook: {e}")
        raise HTTPException(status_code=500, detail=str(e))


from fastapi import Header
