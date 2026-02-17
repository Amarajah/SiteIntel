"""
SQLAlchemy models matching Django's database tables.

CRITICAL RULES:
1. Table names must exactly match Django's: crawl_crawlsession, crawl_page
2. Column names must exactly match Django's field names
3. FastAPI READS all columns but WRITES only the AI classification columns
4. Never run Alembic migrations — Django owns the schema

Django UUID note: Django stores UUIDs without hyphens in PostgreSQL.
SQLAlchemy handles this automatically with the UUID type.
"""

from uuid6 import uuid7
from sqlalchemy import (
    Column, String, Integer, Float, Boolean,
    DateTime, Text, ForeignKey, JSON
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from .database import Base


class CrawlSession(Base):
    """
    Maps to Django's crawl_crawlsession table.
    FastAPI reads this to find which sessions need classification.
    """
    __tablename__ = "crawl_crawlsession"

    # Core fields FastAPI needs to read
    id                    = Column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    domain                = Column(String(255))
    status                = Column(String(30))
    pages_crawled         = Column(Integer, default=0)
    created_at            = Column(DateTime)
    completed_at          = Column(DateTime, nullable=True)

    # Classification status — FastAPI writes this field
    classification_status = Column(String(20), default="not_started")

    # Opportunity detection fields (AI results)

    opportunities     = Column(JSON,    nullable=True, default=list)
    executive_summary = Column(Text,    nullable=True)
    opportunity_status = Column(String(20), default='not_started')

    # Relationship to pages
    pages = relationship("Page", back_populates="crawl_session")


class Page(Base):
    """
    Maps to Django's crawl_page table.
    FastAPI reads SEO fields, writes AI classification fields.
    """
    __tablename__ = "crawl_page"

    # Identity 
    id               = Column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    crawl_session_id = Column(UUID(as_uuid=True), ForeignKey("crawl_crawlsession.id"))
    url              = Column(String(2048))

    # ── Fields FastAPI READS for classification (14 signal fields)
    title                      = Column(String(500))
    meta_description           = Column(Text)
    word_count                 = Column(Integer, default=0)
    sentence_count             = Column(Integer, default=0)
    readability_score          = Column(Float, nullable=True)
    h1_count                   = Column(Integer, default=0)
    h2_count                   = Column(Integer, default=0)
    image_count                = Column(Integer, default=0)
    images_without_alt         = Column(Integer, default=0)
    response_time_ms           = Column(Integer, default=0)
    is_duplicate_title         = Column(Boolean, default=False)
    is_duplicate_description   = Column(Boolean, default=False)
    meta_description_length    = Column(Integer, default=0)
    title_length               = Column(Integer, default=0)

    # Fields FastAPI WRITES (AI classification results)
    ai_content_type      = Column(String(50),  nullable=True)
    content_depth        = Column(String(20),  nullable=True)
    page_intent          = Column(String(20),  nullable=True)
    seo_issues           = Column(JSON,        nullable=True)
    quality_score        = Column(Integer,     nullable=True)
    quality_band         = Column(String(20),  nullable=True)
    ai_summary           = Column(Text,        nullable=True)
    classified_at        = Column(DateTime,    nullable=True)
    classification_model = Column(String(50),  nullable=True)

    # Relationship back to session
    crawl_session = relationship("CrawlSession", back_populates="pages")