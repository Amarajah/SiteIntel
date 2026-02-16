"""
Health check endpoint.
Used by Docker healthcheck and Django to verify FastAPI is alive
before sending classification requests.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from ..database import get_db

router = APIRouter()


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """
    GET /health
    Returns service status + DB connectivity check.
    Django calls this before /classify/ to avoid sending requests
    to a down service.
    """
    try:
        # Lightweight DB ping — just checks the connection is alive
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)}"

    return {
        "status":   "healthy",
        "service":  "siteintel-ai-classifier",
        "database": db_status,
        "version":  "1.0.0",
    }