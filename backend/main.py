"""
IntelliKnow KMS - Main Application Entry Point
"""
import os
import sys
import logging
from contextlib import asynccontextmanager

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from core.config import settings, ensure_directories
from models.database import init_database
from api.routes import router
from services.telegram_service import telegram_service
from services.teams_service import teams_service
from core.orchestrator import orchestrator

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('./logs/intelliknow.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)


async def handle_query(query: str, source: str, user_id: str = None):
    """Handle queries from frontend integrations"""
    from sqlalchemy.orm import Session
    from models.database import get_engine, get_session_factory
    
    # Create a new session for this async context
    SessionLocal = get_session_factory()
    db = SessionLocal()
    
    try:
        from models.database import IntentSpace
        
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
        
        # Process query
        result = orchestrator.process_query(
            query=query,
            intent_spaces=spaces_data,
            source=source,
            user_id=user_id
        )
        
        return result
        
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler"""
    logger.info("Starting IntelliKnow KMS...")
    
    # Ensure directories exist
    ensure_directories()
    
    # Initialize database
    init_database()
    logger.info("Database initialized")
    
    # Set up query handlers for integrations
    telegram_service.set_query_handler(handle_query)
    teams_service.set_query_handler(handle_query)
    
    # Initialize Telegram bot if configured
    if settings.TELEGRAM_BOT_TOKEN:
        success = await telegram_service.initialize()
        if success:
            await telegram_service.start()
            logger.info("Telegram bot started")
    
    # Initialize Teams bot if configured
    if settings.TEAMS_APP_ID and settings.TEAMS_APP_PASSWORD:
        teams_service.initialize()
        logger.info("Teams bot initialized")
    
    # Create default intent spaces if none exist
    from sqlalchemy.orm import Session
    from models.database import get_session_factory, IntentSpace
    
    SessionLocal = get_session_factory()
    db = SessionLocal()
    
    try:
        existing = db.query(IntentSpace).first()
        if not existing:
            default_spaces = [
                IntentSpace(
                    name="人力资源",
                    description="人事政策、员工福利、招聘流程、培训发展等相关问题",
                    keywords=["员工", "招聘", "培训", "薪资", "福利", "假期", "考勤", "绩效", "离职", "入职"],
                    is_default=True
                ),
                IntentSpace(
                    name="法务",
                    description="合同管理、合规要求、法律事务、知识产权等相关问题",
                    keywords=["合同", "法律", "合规", "知识产权", "隐私", "条款", "协议", "诉讼"],
                    is_default=True
                ),
                IntentSpace(
                    name="财务",
                    description="报销流程、预算管理、财务政策、采购流程等相关问题",
                    keywords=["报销", "预算", "发票", "采购", "付款", "财务", "费用", "成本"],
                    is_default=True
                )
            ]
            
            for space in default_spaces:
                db.add(space)
            
            db.commit()
            logger.info("Created default intent spaces")
    finally:
        db.close()
    
    logger.info("IntelliKnow KMS started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down IntelliKnow KMS...")
    
    # Stop Telegram bot
    await telegram_service.stop()
    
    logger.info("IntelliKnow KMS shutdown complete")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered Knowledge Management System with multi-frontend integration",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router)

# Serve static files (frontend)
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")


@app.get("/")
async def root():
    """Root endpoint - serve frontend or API info"""
    index_path = os.path.join(frontend_path, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "api_prefix": settings.API_PREFIX,
        "docs_url": f"{settings.API_PREFIX}/docs" if hasattr(app, 'docs_url') else None
    }


@app.get("/api")
async def api_info():
    """API info endpoint"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "endpoints": {
            "health": f"{settings.API_PREFIX}/health",
            "status": f"{settings.API_PREFIX}/status",
            "documents": f"{settings.API_PREFIX}/documents",
            "intent_spaces": f"{settings.API_PREFIX}/intent-spaces",
            "query": f"{settings.API_PREFIX}/query",
            "integrations": f"{settings.API_PREFIX}/integrations",
            "analytics": f"{settings.API_PREFIX}/analytics/dashboard"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
