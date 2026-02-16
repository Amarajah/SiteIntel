"""
Database connection for FastAPI.

Connects to the SAME PostgreSQL database as Django.
FastAPI reads page data and writes only AI classification fields.

Ownership rule:
  Django owns: all schema migrations, core page fields, crawl session logic
  FastAPI owns: ai_content_type, content_depth, page_intent, seo_issues,
                quality_score, quality_band, ai_summary, classified_at,
                classification_model
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from dotenv import load_dotenv

load_dotenv()


def get_database_url() -> str:
    """Build PostgreSQL connection URL from environment variables."""
    user     = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    host     = os.getenv("DB_HOST", "postgres")
    port     = os.getenv("DB_PORT", "5432")
    db       = os.getenv("POSTGRES_DB")

    if not all([user, password, db]):
        raise ValueError(
            "Missing required DB env vars: POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB"
        )

    return f"postgresql://{user}:{password}@{host}:{port}/{db}"


engine = create_engine(
    get_database_url(),
    pool_pre_ping=True,    # Verify connection is alive before using it
    pool_size=5,           # Max 5 connections (we only need a few — small service)
    max_overflow=10,
    echo=False,            # Set True temporarily only if you need to debug SQL
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """
    FastAPI dependency — yields a DB session and closes it after the request.
    Usage in route: db: Session = Depends(get_db)
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()