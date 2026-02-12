"""
Detect duplicate titles and meta descriptions within a crawl.
"""

import logging

logger = logging.getLogger(__name__)


def detect_duplicates(crawl_session):
    """
    Detect duplicate titles and meta descriptions.
    Marks pages as duplicates and links to original.
    
    Args:
        crawl_session: CrawlSession instance
    """
    
    pages = crawl_session.pages.all()
    
    # Track first occurrence of each title/description
    title_map = {}
    description_map = {}
    
    duplicate_title_count = 0
    duplicate_description_count = 0
    
    for page in pages:
        # Check title duplicates
        if page.title:
            if page.title in title_map:
                # Duplicate found
                page.is_duplicate_title = True
                page.duplicate_of = title_map[page.title]
                page.save()
                duplicate_title_count += 1
            else:
                # First occurrence
                title_map[page.title] = page
        
        # Check meta description duplicates
        if page.meta_description:
            if page.meta_description in description_map:
                # Duplicate found
                page.is_duplicate_description = True
                if not page.duplicate_of:  # Don't overwrite if already set
                    page.duplicate_of = description_map[page.meta_description]
                page.save()
                duplicate_description_count += 1
            else:
                # First occurrence
                description_map[page.meta_description] = page
    
    logger.info(
        f"Duplicate detection complete for crawl {crawl_session.id}: "
        f"{duplicate_title_count} duplicate titles, "
        f"{duplicate_description_count} duplicate descriptions"
    )
    
    return {
        'duplicate_titles': duplicate_title_count,
        'duplicate_descriptions': duplicate_description_count
    }