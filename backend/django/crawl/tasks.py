"""
Celery tasks for asynchronous crawling.
"""

from .ws_events import (
    push_crawl_started,
    push_crawl_completed,
    push_classification_started,
    push_classification_completed,
    push_opportunities_started,
    push_opportunities_completed,
    push_all_complete,
    push_error,
)

from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import logging
import httpx

from .models import CrawlSession, DomainCrawlLock
from .spider import SpiderRunner
from .duplicate_detector import detect_duplicates


logger = logging.getLogger(__name__)

FASTAPI_URL = "http://fastapi:8001"

def check_fastapi_health() -> bool:
    """
    Quick health check before attempting classification.
    Returns True if FastAPI is reachable, False otherwise.
    Saves a wasted classification attempt if FastAPI is down.
    """
    try:
        response = httpx.get(f"{FASTAPI_URL}/health", timeout=5.0)
        return response.status_code == 200
    except Exception:
        return False

@shared_task(bind=True, name='crawl.tasks.crawl_website')
def crawl_website_task(self, crawl_session_id):
    """
    Main crawl task - runs spider asynchronously.
    
    Args:
        crawl_session_id: UUID of CrawlSession
    
    Returns:
        dict with status and message
    """
    
    try:
        # Load crawl session
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
        
        logger.info(f"Starting crawl for domain: {crawl_session.domain}")
        
        # Update status to crawling
        crawl_session.status = 'crawling'
        crawl_session.save()

        # ── WebSocket: crawl started ──────────────────────────────
        push_crawl_started(
            crawl_id=str(crawl_session_id),
            domain=crawl_session.domain,
        )
        
        # Run spider
        runner = SpiderRunner(crawl_session)
        runner.run()

        # IMPORTANT: reload updated values
        crawl_session.refresh_from_db()
        
        # Detect duplicates after crawl completes
        logger.info(f"Detecting duplicates for crawl: {crawl_session.id}")
        detect_duplicates(crawl_session)
        
        # Mark as completed
        crawl_session.mark_completed()
        
        # Create domain lock (30 minute cooldown)
        DomainCrawlLock.create_lock(
            user=crawl_session.created_by,
            domain=crawl_session.domain,
            crawl_session=crawl_session,
            cooldown_minutes=30
        )
        
         # ── WebSocket: crawl completed ────────────────────────────
        push_crawl_completed(
            crawl_id=str(crawl_session_id),
            domain=crawl_session.domain,
            pages_crawled=crawl_session.pages_crawled,
            pages_failed=crawl_session.pages_failed,
        )

        logger.info(
            f"Crawl completed: {crawl_session.domain} "
            f"({crawl_session.pages_crawled} pages, "
            f"{crawl_session.pages_failed} failed)"
        )
        
        # ── Trigger AI classification after crawl completes ───────
        # Only classify if we actually crawled some pages
        if crawl_session.pages_crawled > 0:
            logger.info(f"Queuing classification for session {crawl_session_id}")
            classify_pages_task.delay(str(crawl_session_id))
        else:
            logger.info(f"Skipping classification — no pages crawled")
            push_all_complete(str(crawl_session_id))
        
        return {
            'status': 'completed',
            'pages_crawled': crawl_session.pages_crawled,
            'pages_failed': crawl_session.pages_failed,
            'message': f'Successfully crawled {crawl_session.pages_crawled} pages'
        }
        
    except CrawlSession.DoesNotExist:
        error_msg = f"CrawlSession {crawl_session_id} not found"
        logger.error(error_msg)
        return {
            'status': 'error',
            'message': error_msg
        }
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Crawl failed for {crawl_session_id}: {error_msg}", exc_info=True)
        
        # Mark crawl as failed
        try:
            crawl_session = CrawlSession.objects.get(id=crawl_session_id)
            crawl_session.mark_failed(error_msg)
            push_error(str(crawl_session_id), f"Crawl failed: {error_msg}")
        except:
            pass
        
        return {
            'status': 'error',
            'message': error_msg
        }

@shared_task(
    bind=True,
    name='crawl.tasks.classify_pages',
    max_retries=3,
    default_retry_delay=15,    # Wait 15s before retry (FastAPI may be temporarily down)
)
def classify_pages_task(self, crawl_session_id: str):
    """
    AI classification task.
    Fires automatically after crawl_website_task completes.
    Also triggered manually via POST /api/crawls/{id}/retry_classification/

    Retry strategy:
      Attempt 1: immediately after crawl
      Attempt 2: 15 seconds later
      Attempt 3: 15 seconds after that
      After 3 failures: classification_status = 'failed'
    """
    try:
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
    except CrawlSession.DoesNotExist:
        logger.error(f"CrawlSession {crawl_session_id} not found for classification")
        return {'status': 'error', 'message': 'Session not found'}

    # Early health check to avoid unnecessary retries if FastAPI is down
    if not check_fastapi_health():
        logger.warning(
            f"FastAPI is unreachable — will retry "
            f"(attempt {self.request.retries + 1}/{self.max_retries + 1})"
        )
        raise self.retry(exc=Exception("FastAPI health check failed"))
    
    try:
        # Mark as pending so insights endpoint shows loading state
        crawl_session.classification_status = 'pending'
        crawl_session.save()

        # ── WebSocket: classification started ─────────────────────
        push_classification_started(str(crawl_session_id))

        logger.info(f"Calling FastAPI classify for session {crawl_session_id}")

        # Call FastAPI microservice
        response = httpx.post(
            f"{FASTAPI_URL}/classify",
            json={"crawl_session_id": crawl_session_id},
            timeout=120.0,    # 5 pages × ~20s per OpenAI call = ~100s max
        )

        response.raise_for_status()
        result = response.json()

        # ── WebSocket: classification completed ───────────────────
        push_classification_completed(
            crawl_id=str(crawl_session_id),
            pages_classified=result.get('pages_classified', 0),
        )

        logger.info(
            f"Classification complete for {crawl_session.domain}: "
            f"{result.get('pages_classified')}/{result.get('pages_attempted')} pages"
        )

        # ── ADD: trigger opportunity detection ────────────────────
        if result.get('pages_classified', 0) > 0:
            logger.info(
                f"Queuing opportunity detection for "
                f"session {crawl_session_id}"
            )
            detect_opportunities_task.delay(str(crawl_session_id))
        else:
            logger.warning(
                f"Skipping opportunity detection — "
                f"no pages were classified"
            )

        return {
            'status':           'completed',
            'pages_classified': result.get('pages_classified'),
            'message':          result.get('message'),
        }

    except httpx.TimeoutException:
        error_msg = "FastAPI classification timed out"
        logger.warning(f"{error_msg} for session {crawl_session_id} — retrying")
        raise self.retry(exc=Exception(error_msg))

    except httpx.HTTPStatusError as e:
        error_msg = f"FastAPI returned {e.response.status_code}"
        logger.warning(f"{error_msg} for session {crawl_session_id} — retrying")
        raise self.retry(exc=e)

    except Exception as e:
        error_msg = str(e)
        logger.error(
            f"Classification failed for {crawl_session_id}: {error_msg}",
            exc_info=True
        )

        # If we've hit max retries, mark as failed
        if self.request.retries >= self.max_retries:
            logger.error(
                f"Classification exhausted all retries for {crawl_session_id} "
                f"— marking as failed"
            )
            try:
                crawl_session.classification_status = 'failed'
                crawl_session.save()
            except:
                pass
            return {'status': 'failed', 'message': error_msg}

        raise self.retry(exc=Exception(error_msg))
    
@shared_task(
    bind=True,
    name='crawl.tasks.detect_opportunities',
    max_retries=3,
    default_retry_delay=60,
)
def detect_opportunities_task(self, crawl_session_id: str):
    """
    Opportunity detection task.
    Fires automatically after classify_pages_task completes.
    Also triggered manually via POST /api/crawls/{id}/retry_opportunities/

    Calls FastAPI POST /opportunities/ which:
      - Reads ALL crawled pages
      - Detects SEO patterns across entire site
      - Generates executive summary (one OpenAI call)
      - Writes results to CrawlSession
    """

    try:
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
    except CrawlSession.DoesNotExist:
        logger.error(
            f"CrawlSession {crawl_session_id} not found "
            f"for opportunity detection"
        )
        return {'status': 'error', 'message': 'Session not found'}

    # Health check before attempting
    if not check_fastapi_health():
        logger.warning(
            f"FastAPI unreachable for opportunity detection — "
            f"retrying (attempt {self.request.retries + 1}/"
            f"{self.max_retries + 1})"
        )
        raise self.retry(exc=Exception("FastAPI health check failed"))

    try:
        crawl_session.opportunity_status = 'pending'
        crawl_session.save()

        # ── WebSocket: opportunities started ──────────────────────
        push_opportunities_started(str(crawl_session_id))

        logger.info(
            f"Calling FastAPI /opportunities/ for "
            f"session {crawl_session_id}"
        )

        response = httpx.post(
            f"{FASTAPI_URL}/opportunities",
            json={"crawl_session_id": crawl_session_id},
            timeout=60.0,    # Faster than classify — only one OpenAI call
        )

        response.raise_for_status()
        result = response.json()

        # Fetch executive summary to include in WebSocket event
        crawl_session.refresh_from_db()

        # ── WebSocket: opportunities completed ────────────────────
        push_opportunities_completed(
            crawl_id=str(crawl_session_id),
            opportunities_found=result.get('opportunities_found', 0),
            executive_summary=crawl_session.executive_summary or "",
        )

        # ── WebSocket: everything done ────────────────────────────
        push_all_complete(str(crawl_session_id))
        
        logger.info(
            f"Opportunity detection complete for "
            f"{crawl_session.domain}: "
            f"{result.get('opportunities_found')} opportunities found"
        )

        return {
            'status':               'completed',
            'opportunities_found':  result.get('opportunities_found'),
            'message':              result.get('message'),
        }

    except httpx.TimeoutException:
        error_msg = "FastAPI opportunity detection timed out"
        logger.warning(
            f"{error_msg} for session {crawl_session_id} — retrying"
        )
        raise self.retry(exc=Exception(error_msg))

    except httpx.HTTPStatusError as e:
        error_msg = f"FastAPI returned {e.response.status_code}"
        logger.warning(
            f"{error_msg} for session {crawl_session_id} — retrying"
        )
        raise self.retry(exc=e)

    except Exception as e:
        error_msg = str(e)
        logger.error(
            f"Opportunity detection failed for "
            f"{crawl_session_id}: {error_msg}",
            exc_info=True
        )

        if self.request.retries >= self.max_retries:
            logger.error(
                f"Opportunity detection exhausted all retries "
                f"for {crawl_session_id} — marking as failed"
            )
            try:
                crawl_session.opportunity_status = 'failed'
                crawl_session.save()
            except:
                pass
            return {'status': 'failed', 'message': error_msg}

        raise self.retry(exc=Exception(error_msg))
 
@shared_task(name='crawl.tasks.cleanup_old_crawls')
def cleanup_old_crawls():
    """
    Periodic task to delete crawls older than 60 days.
    Runs daily at 2 AM (configured in celery.py).
    """
    
    try:
        cutoff_date = timezone.now() - timedelta(days=60)
        
        # Find old crawls
        old_crawls = CrawlSession.objects.filter(created_at__lt=cutoff_date)
        count = old_crawls.count()
        
        if count > 0:
            logger.info(f"Deleting {count} crawl sessions older than 60 days")
            
            # Delete (cascades to pages)
            old_crawls.delete()
            
            logger.info(f"Successfully deleted {count} old crawl sessions")
            
            return {
                'status': 'success',
                'deleted_count': count,
                'message': f'Deleted {count} crawl sessions older than 60 days'
            }
        else:
            logger.info("No old crawls to delete")
            return {
                'status': 'success',
                'deleted_count': 0,
                'message': 'No crawls older than 60 days found'
            }
            
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Cleanup task failed: {error_msg}", exc_info=True)
        return {
            'status': 'error',
            'message': error_msg
        }


@shared_task(name='crawl.tasks.cleanup_expired_locks')
def cleanup_expired_locks():
    """
    Clean up expired domain locks.
    Can be run periodically or manually.
    """
    
    try:
        now = timezone.now()
        
        # Find expired locks
        expired_locks = DomainCrawlLock.objects.filter(locked_until__lt=now)
        count = expired_locks.count()
        
        if count > 0:
            logger.info(f"Deleting {count} expired domain locks")
            expired_locks.delete()
            
            return {
                'status': 'success',
                'deleted_count': count,
                'message': f'Deleted {count} expired domain locks'
            }
        else:
            return {
                'status': 'success',
                'deleted_count': 0,
                'message': 'No expired locks found'
            }
            
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Lock cleanup failed: {error_msg}", exc_info=True)
        return {
            'status': 'error',
            'message': error_msg
        }