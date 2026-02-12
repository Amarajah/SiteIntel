"""
Celery tasks for asynchronous crawling.
"""

from celery import shared_task
from django.utils import timezone
from datetime import timedelta
import logging

from .models import CrawlSession, DomainCrawlLock
from .spider import SpiderRunner
from .duplicate_detector import detect_duplicates

logger = logging.getLogger(__name__)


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
        
        logger.info(
            f"Crawl completed: {crawl_session.domain} "
            f"({crawl_session.pages_crawled} pages, "
            f"{crawl_session.pages_failed} failed)"
        )
        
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
        except:
            pass
        
        return {
            'status': 'error',
            'message': error_msg
        }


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