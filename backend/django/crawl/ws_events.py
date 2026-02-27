"""
WebSocket event publisher.

Called by Celery tasks to push real-time status updates
to connected WebSocket clients.

All functions are synchronous — Celery tasks are sync.
async_to_sync bridges the gap to the async channel layer.
"""

import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

logger = logging.getLogger(__name__)


def push_event(crawl_id: str, event_type: str, data: dict = None):
    """
    Publish an event to all WebSocket clients watching a crawl.

    Args:
        crawl_id:   UUID string of the CrawlSession
        event_type: Must match a handler method in CrawlConsumer
                    e.g. "crawl_started", "classification_completed"
        data:       Dict of data to send with the event
    """
    try:
        channel_layer = get_channel_layer()
        group_name    = f"crawl_{crawl_id}"

        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": event_type,     # Maps to consumer method name
                "data": data or {},
            }
        )

        logger.debug(
            f"WebSocket event pushed: {event_type} → {group_name}"
        )

    except Exception as e:
        # Never let WebSocket publishing crash a Celery task
        # If Redis is down, the crawl should still complete
        logger.error(f"WebSocket event push failed ({event_type}): {e}", exc_info=True)
        raise 

# ── Convenience functions — one per event type ────────────────────

def push_crawl_started(crawl_id: str, domain: str):
    push_event(crawl_id, "crawl_started", {
        "domain":       domain,
        "message":      f"Crawl started for {domain}",
    })


def push_crawl_completed(crawl_id: str, domain: str, pages_crawled: int, pages_failed: int):
    push_event(crawl_id, "crawl_completed", {
        "domain":        domain,
        "pages_crawled": pages_crawled,
        "pages_failed":  pages_failed,
        "message":       f"Crawl complete — {pages_crawled} pages found",
    })


def push_classification_started(crawl_id: str):
    push_event(crawl_id, "classification_started", {
        "message": "AI page analysis started",
    })


def push_classification_completed(crawl_id: str, pages_classified: int):
    push_event(crawl_id, "classification_completed", {
        "pages_classified": pages_classified,
        "message":          f"{pages_classified} pages analysed by AI",
    })


def push_opportunities_started(crawl_id: str):
    push_event(crawl_id, "opportunities_started", {
        "message": "Opportunity detection started",
    })


def push_opportunities_completed(
    crawl_id: str,
    opportunities_found: int,
    executive_summary: str
):
    push_event(crawl_id, "opportunities_completed", {
        "opportunities_found": opportunities_found,
        "executive_summary":   executive_summary,
        "message":             f"{opportunities_found} SEO opportunities detected",
    })


def push_all_complete(crawl_id: str):
    """
    Final event. Consumer will close the connection
    30 seconds after receiving this.
    """
    push_event(crawl_id, "all_complete", {
        "message":  "All analysis complete",
        "crawl_id": crawl_id,
    })


def push_error(crawl_id: str, message: str):
    push_event(crawl_id, "ws_error", {
        "message": message,
    })