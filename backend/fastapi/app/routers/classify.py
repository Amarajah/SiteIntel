"""
Classification endpoint.
Django calls POST /classify/ after a crawl completes.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CrawlSession, Page
from ..services.scorer import select_pages_for_classification
from ..services.classifier import classify_page

logger = logging.getLogger(__name__)
router = APIRouter()


class ClassifyRequest(BaseModel):
    crawl_session_id: str


class ClassifyResponse(BaseModel):
    crawl_session_id:  str
    pages_classified:  int
    pages_attempted:   int
    classification_status: str
    message:           str


@router.post("/classify", response_model=ClassifyResponse)
def classify_crawl_session(
    request: ClassifyRequest,
    db: Session = Depends(get_db),
):
    """
    POST /classify
    Body: {"crawl_session_id": "uuid"}

    Flow:
    1. Load all pages for the crawl session
    2. Score every page using the SEO scoring algorithm
    3. Select 5 representative pages (1 excellent, 2 mid, 2 poor)
    4. Classify each selected page with GPT-4o-mini
    5. Write results back to the crawl_page table
    6. Update classification_status on crawl_crawlsession
    7. Return summary

    To be Called by Django's classify_pages_task Celery task.
    """

    # ── Load crawl session ────────────────────────────────────────
    session = db.query(CrawlSession).filter(
        CrawlSession.id == request.crawl_session_id
    ).first()

    if not session:
        raise HTTPException(
            status_code=404,
            detail=f"CrawlSession {request.crawl_session_id} not found"
        )

    if session.status != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot classify session with status '{session.status}'. Must be 'completed'."
        )

    # ── Mark as processing ────────────────────────────────────────
    session.classification_status = "processing"
    db.commit()

    # ── Load all pages for this session ───────────────────────────
    pages = db.query(Page).filter(
        Page.crawl_session_id == request.crawl_session_id
    ).all()

    if not pages:
        session.classification_status = "failed"
        db.commit()
        raise HTTPException(
            status_code=404,
            detail="No pages found for this crawl session"
        )

    logger.info(
        f"Starting classification for session {request.crawl_session_id} "
        f"({len(pages)} total pages)"
    )

    # ── Select representative pages ───────────────────────────────
    selected = select_pages_for_classification(pages, target=5)
    logger.info(f"Selected {len(selected)} pages for classification")

    # ── Classify each selected page ───────────────────────────────
    pages_classified = 0
    pages_attempted  = len(selected)

    for page, scored_page in selected:
        logger.info(
            f"Classifying page: {page.url} "
            f"(score={scored_page.score}, band={scored_page.band})"
        )

        result = classify_page(page, scored_page)

        if result:
            # Write AI fields to the page row
            page.ai_content_type      = result["ai_content_type"]
            page.content_depth        = result["content_depth"]
            page.page_intent          = result["page_intent"]
            page.seo_issues           = result["seo_issues"]
            page.quality_score        = result["quality_score"]
            page.quality_band         = result["quality_band"]
            page.ai_summary           = result["ai_summary"]
            page.classified_at        = result["classified_at"]
            page.classification_model = result["classification_model"]

            db.add(page)
            pages_classified += 1
        else:
            logger.warning(f"Classification failed for page {page.url}")

    # ── Commit all page updates ───────────────────────────────────
    db.commit()

    # ── Update session classification status ──────────────────────
    if pages_classified > 0:
        session.classification_status = "completed"
        final_status = "completed"
        message = f"Successfully classified {pages_classified}/{pages_attempted} pages"
    else:
        session.classification_status = "failed"
        final_status = "failed"
        message = "All classification attempts failed"

    db.commit()

    logger.info(f"Classification complete: {message}")

    return ClassifyResponse(
        crawl_session_id=request.crawl_session_id,
        pages_classified=pages_classified,
        pages_attempted=pages_attempted,
        classification_status=final_status,
        message=message,
    )