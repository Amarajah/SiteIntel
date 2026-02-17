"""
Opportunity detection endpoint.
Django calls POST /opportunities/ after classification completes.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CrawlSession, Page
from ..services.opportunity_detector import detect_opportunities, build_summary_context
from ..services.summarizer import generate_executive_summary

logger = logging.getLogger(__name__)
router = APIRouter()


class OpportunityRequest(BaseModel):
    crawl_session_id: str


class OpportunityResponse(BaseModel):
    crawl_session_id:     str
    opportunities_found:  int
    opportunity_status:   str
    message:              str


@router.post("/opportunities", response_model=OpportunityResponse)
def detect_crawl_opportunities(
    request: OpportunityRequest,
    db: Session = Depends(get_db),
):
    """
    POST /opportunities
    Body: {"crawl_session_id": "uuid"}

    Flow:
    1. Load ALL pages for the session from DB
    2. Load the 5 AI-classified pages separately
    3. Run pattern detection across all pages
    4. Build structured context for GPT
    5. Generate executive summary (one OpenAI call for the whole session, not per page)
    6. Write opportunities + summary to crawl_crawlsession
    7. Return summary to Django

    Called by Django's detect_opportunities_task Celery task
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
            detail=f"Cannot detect opportunities for session "
                   f"with status '{session.status}'. Must be 'completed'."
        )

    # ── Mark as processing ────────────────────────────────────────
    session.opportunity_status = "processing"
    db.commit()

    # ── Load ALL pages ────────────────────────────────────────────
    all_pages = db.query(Page).filter(
        Page.crawl_session_id == request.crawl_session_id
    ).all()

    if not all_pages:
        session.opportunity_status = "failed"
        db.commit()
        raise HTTPException(
            status_code=404,
            detail="No pages found for this crawl session"
        )

    # ── Load classified pages separately ──────────────────────────
    classified_pages = [
        p for p in all_pages
        if p.classified_at is not None
    ]

    logger.info(
        f"Detecting opportunities for {session.domain}: "
        f"{len(all_pages)} total pages, "
        f"{len(classified_pages)} classified"
    )

    # ── Detect patterns ───────────────────────────────────────────
    opportunities = detect_opportunities(all_pages, classified_pages)

    logger.info(
        f"Detected {len(opportunities)} opportunities "
        f"for {session.domain}"
    )

    # ── Build summary context + generate executive summary ────────
    summary_context = build_summary_context(
        pages=all_pages,
        classified_pages=classified_pages,
        opportunities=opportunities,
        domain=session.domain,
    )

    logger.info(f"Generating executive summary for {session.domain}")
    executive_summary = generate_executive_summary(summary_context)

    # ── Write results back to CrawlSession ───────────────────────
    session.opportunities      = opportunities
    session.executive_summary  = executive_summary
    session.opportunity_status = "completed"
    db.add(session)
    db.commit()

    logger.info(
        f"Opportunity detection complete for {session.domain}: "
        f"{len(opportunities)} opportunities found"
    )

    return OpportunityResponse(
        crawl_session_id=request.crawl_session_id,
        opportunities_found=len(opportunities),
        opportunity_status="completed",
        message=f"Detected {len(opportunities)} opportunities for {session.domain}",
    )