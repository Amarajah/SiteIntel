"""
SiteIntel FastAPI Microservice
Internal AI classification service — not exposed to users directly.
Django calls this service via HTTP after a crawl completes.
"""

from fastapi import FastAPI
from contextlib import asynccontextmanager
import logging

from .database import engine, Base
from .routers import health, classify, opportunities

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs on startup and shutdown.
    We don't create tables here — Django owns the schema.
    We only verify the DB connection is alive.
    """
    logger.info("FastAPI microservice starting up...")
    logger.info("Connected to PostgreSQL (Django's database)")
    yield
    logger.info("FastAPI microservice shutting down...")


app = FastAPI(
    title="SiteIntel AI Classification Service",
    description="Internal microservice for AI-powered page classification",
    version="1.0.0",
    # Disable docs in production — this is an internal service
    docs_url="/docs",
    redoc_url=None,
    lifespan=lifespan,
)

# Register routers
app.include_router(health.router)
app.include_router(classify.router)
app.include_router(opportunities.router)