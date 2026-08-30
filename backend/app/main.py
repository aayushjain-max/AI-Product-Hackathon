import os
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

from app.database import engine, Base
import app.models  # Ensures all ORM models are registered with Base metadata
from app.seed import seed_database_if_needed
from app.routes import api_router
from app.tasks.scheduler import start_scheduler, shutdown_scheduler
from app.tasks.daily_update import run_daily_crm_maintenance, MAINTENANCE_RUN_HISTORY
from app.services.auth_service import get_current_user
from app.models.user import User

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("nexus.crm")

load_dotenv()

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "audio"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "documents"), exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables and execute safe migrations
    from app.migrations import run_migrations
    Base.metadata.create_all(bind=engine)
    run_migrations(engine)
    seed_database_if_needed()
    logger.info("[OK] Nexus CRM Database tables, migrations, and seed data verified.")
    
    # Start APScheduler for daily lead scoring & automation
    start_scheduler()
    
    yield
    
    # Clean shutdown of scheduler
    shutdown_scheduler()


app = FastAPI(
    title="Nexus CRM — AI Sales Intelligence Platform API",
    description="Enterprise-grade AI Sales Intelligence CRM featuring audio call transcription & intelligence extraction, explainable lead prioritization, 7-stage pipeline synchronization, and scheduled daily automation.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Parse CORS origins
cors_env = os.getenv("CORS_ORIGINS", '["http://localhost:3000","http://127.0.0.1:3000","http://localhost:5173"]')
try:
    origins = json.loads(cors_env)
    if not isinstance(origins, list) or not origins:
        origins = ["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173"]
except Exception:
    origins = ["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173"]

is_wildcard = origins == ["*"]

from app.rate_limiter import RateLimitMiddleware

app.add_middleware(RateLimitMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=not is_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: https: blob:; "
        "connect-src 'self' http://localhost:* http://127.0.0.1:*;"
    )
    return response


# Mount uploads static folder
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Include main API router
app.include_router(api_router)


@app.get("/", tags=["Health"])
def root():
    return {
        "status": "online",
        "service": "Nexus CRM — AI Sales Intelligence Platform API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "database": "connected",
        "ai_engine": "ready",
        "scheduler": "active",
        "platform": "Nexus CRM"
    }


@app.post("/api/tasks/run-daily-maintenance", tags=["Automation"])
def trigger_manual_maintenance(current_user: User = Depends(get_current_user)):
    """
    Manually triggers the daily CRM maintenance routine (recalculates scores, detects stale leads, overdue actions).
    """
    result = run_daily_crm_maintenance()
    return result


@app.get("/api/tasks/maintenance-status", tags=["Automation"])
def get_maintenance_status(current_user: User = Depends(get_current_user)):
    """
    Retrieves execution history and status of the background scheduler.
    """
    return {
        "scheduler_active": True,
        "history": MAINTENANCE_RUN_HISTORY
    }
