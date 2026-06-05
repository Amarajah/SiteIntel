"""
Celery tasks - updated to use requests-based crawler.
"""

from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import logging
import httpx
from django.conf import settings

from .models import CrawlSession, DomainCrawlLock
from .crawler import CrawlerRunner
from .duplicate_detector import detect_duplicates

logger = logging.getLogger(__name__)

FASTAPI_URL = settings.FASTAPI_URL

def check_fastapi_health() -> bool:
    try:
        response = httpx.get(f"{FASTAPI_URL}/health", timeout=5.0)
        return response.status_code == 200
    except Exception:
        return False

@shared_task(bind=True, name='crawl.tasks.crawl_website')
def crawl_website_task(self, crawl_session_id):
    """
    Main crawl task - uses requests-based crawler.
    """
    # Import WebSocket events inside task
    from .ws_events import (
        push_crawl_started,
        push_crawl_completed,
        push_error,
    )
    
    try:
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
        
        logger.info(f"Starting crawl for domain: {crawl_session.domain}")
        
        # Update status
        crawl_session.status = 'crawling'
        crawl_session.save()

        # Push WebSocket event
        push_crawl_started(
            crawl_id=str(crawl_session_id),
            domain=crawl_session.domain,
        )
        
        # Run crawler
        runner = CrawlerRunner(crawl_session)
        runner.run()

        # Reload updated values
        crawl_session.refresh_from_db()
        
        # Detect duplicates
        logger.info(f"Detecting duplicates for crawl: {crawl_session.id}")
        detect_duplicates(crawl_session)
        
        # Mark as completed (already done in runner, but ensure it)
        if crawl_session.status != 'completed':
            crawl_session.mark_completed()
        
        # Create domain lock
        DomainCrawlLock.create_lock(
            user=crawl_session.created_by,
            domain=crawl_session.domain,
            crawl_session=crawl_session,
            cooldown_minutes=30
        )
        
        # Push WebSocket event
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
        
        # Trigger AI classification
        if crawl_session.pages_crawled > 0:
            logger.info(f"Queuing classification for session {crawl_session_id}")
            classify_pages_task.delay(str(crawl_session_id))
        else:
            logger.info(f"Skipping classification — no pages crawled")
            from .ws_events import push_all_complete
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
        return {'status': 'error', 'message': error_msg}
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Crawl failed for {crawl_session_id}: {error_msg}", exc_info=True)
        
        try:
            crawl_session = CrawlSession.objects.get(id=crawl_session_id)
            crawl_session.mark_failed(error_msg)
            push_error(str(crawl_session_id), f"Crawl failed: {error_msg}")
        except:
            pass
        
        return {'status': 'error', 'message': error_msg}

@shared_task(
    bind=True,
    name='crawl.tasks.classify_pages',
    max_retries=3,
    default_retry_delay=15,
)
def classify_pages_task(self, crawl_session_id: str):
    """AI classification task."""
    from .ws_events import (
        push_classification_started,
        push_classification_completed,
    )
    
    try:
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
    except CrawlSession.DoesNotExist:
        logger.error(f"CrawlSession {crawl_session_id} not found for classification")
        return {'status': 'error', 'message': 'Session not found'}

    if not check_fastapi_health():
        logger.warning(
            f"FastAPI unreachable — retrying "
            f"(attempt {self.request.retries + 1}/{self.max_retries + 1})"
        )
        raise self.retry(exc=Exception("FastAPI health check failed"))
    
    try:
        crawl_session.classification_status = 'pending'
        crawl_session.save()

        push_classification_started(str(crawl_session_id))

        logger.info(f"Calling FastAPI classify for session {crawl_session_id}")

        response = httpx.post(
            f"{FASTAPI_URL}/classify",
            json={"crawl_session_id": crawl_session_id},
            timeout=120.0,
        )

        response.raise_for_status()
        result = response.json()

        push_classification_completed(
            crawl_id=str(crawl_session_id),
            pages_classified=result.get('pages_classified', 0),
        )

        logger.info(
            f"Classification complete for {crawl_session.domain}: "
            f"{result.get('pages_classified')}/{result.get('pages_attempted')} pages"
        )

        if result.get('pages_classified', 0) > 0:
            logger.info(f"Queuing opportunity detection for session {crawl_session_id}")
            detect_opportunities_task.delay(str(crawl_session_id))
        else:
            logger.warning(f"Skipping opportunity detection — no pages classified")

        return {
            'status': 'completed',
            'pages_classified': result.get('pages_classified'),
            'message': result.get('message'),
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

        if self.request.retries >= self.max_retries:
            logger.error(
                f"Classification exhausted retries for {crawl_session_id} — marking failed"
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
    """Opportunity detection task."""
    from .ws_events import (
        push_opportunities_started,
        push_opportunities_completed,
        push_all_complete,
    )
    
    try:
        crawl_session = CrawlSession.objects.get(id=crawl_session_id)
    except CrawlSession.DoesNotExist:
        logger.error(f"CrawlSession {crawl_session_id} not found for opportunity detection")
        return {'status': 'error', 'message': 'Session not found'}

    if not check_fastapi_health():
        logger.warning(
            f"FastAPI unreachable for opportunities — retrying "
            f"(attempt {self.request.retries + 1}/{self.max_retries + 1})"
        )
        raise self.retry(exc=Exception("FastAPI health check failed"))

    try:
        crawl_session.opportunity_status = 'pending'
        crawl_session.save()

        push_opportunities_started(str(crawl_session_id))

        logger.info(f"Calling FastAPI /opportunities/ for session {crawl_session_id}")

        response = httpx.post(
            f"{FASTAPI_URL}/opportunities",
            json={"crawl_session_id": crawl_session_id},
            timeout=60.0,
        )

        response.raise_for_status()
        result = response.json()

        crawl_session.refresh_from_db()

        push_opportunities_completed(
            crawl_id=str(crawl_session_id),
            opportunities_found=result.get('opportunities_found', 0),
            executive_summary=crawl_session.executive_summary or "",
        )

        push_all_complete(str(crawl_session_id))
        
        logger.info(
            f"Opportunity detection complete for {crawl_session.domain}: "
            f"{result.get('opportunities_found')} opportunities found"
        )

        return {
            'status': 'completed',
            'opportunities_found': result.get('opportunities_found'),
            'message': result.get('message'),
        }

    except httpx.TimeoutException:
        error_msg = "FastAPI opportunity detection timed out"
        logger.warning(f"{error_msg} for session {crawl_session_id} — retrying")
        raise self.retry(exc=Exception(error_msg))

    except httpx.HTTPStatusError as e:
        error_msg = f"FastAPI returned {e.response.status_code}"
        logger.warning(f"{error_msg} for session {crawl_session_id} — retrying")
        raise self.retry(exc=e)

    except Exception as e:
        error_msg = str(e)
        logger.error(
            f"Opportunity detection failed for {crawl_session_id}: {error_msg}",
            exc_info=True
        )

        if self.request.retries >= self.max_retries:
            logger.error(
                f"Opportunities exhausted retries for {crawl_session_id} — marking failed"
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
    """Periodic task to delete crawls older than 60 days."""
    try:
        cutoff_date = timezone.now() - timedelta(days=60)
        old_crawls = CrawlSession.objects.filter(created_at__lt=cutoff_date)
        count = old_crawls.count()
        
        if count > 0:
            logger.info(f"Deleting {count} crawl sessions older than 60 days")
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
        return {'status': 'error', 'message': error_msg}


@shared_task(name='crawl.tasks.cleanup_expired_locks')
def cleanup_expired_locks():
    """Clean up expired domain locks."""
    try:
        now = timezone.now()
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
        return {'status': 'error', 'message': error_msg}