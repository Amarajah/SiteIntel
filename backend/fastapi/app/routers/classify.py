"""
Classification endpoint
"""

from fastapi import APIRouter

router = APIRouter()


@router.post("/classify")
def classify_pages_stub():
    """Placeholder — to be implemented"""
    return {"message": "Classification endpoint coming soon!"}