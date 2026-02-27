"""
Production crawler using requests + BeautifulSoup.
Replaces Scrapy - proven to work in this environment.
"""

import requests
import time
import logging
from urllib.parse import urlparse
from typing import Set, List
from .extractors import ContentExtractor, LinkExtractor
from .models import CrawlSession, Page

logger = logging.getLogger(__name__)


class WebCrawler:
    """
    Simple, robust web crawler using requests.
    Handles depth-first crawling with configurable limits.
    """
    
    def __init__(self, crawl_session: CrawlSession):
        self.crawl_session = crawl_session
        self.domain = crawl_session.domain
        self.max_pages = crawl_session.max_pages
        self.max_depth = crawl_session.max_depth
        
        # Tracking
        self.pages_crawled = 0
        self.pages_failed = 0
        self.visited_urls: Set[str] = set()
        self.to_crawl: List[tuple] = []  # (url, depth)
        
        # HTTP session for connection pooling
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; SiteIntel/1.0)',
        })
        
        # Start URL
        self.start_url = f"https://{self.domain}"
    
    def run(self):
        """Main crawl loop"""
        logger.info(f"=== CRAWLER: Starting crawl for {self.domain} ===")
        
        # Add start URL to queue
        self.to_crawl.append((self.start_url, 0))
        
        while self.to_crawl and self.pages_crawled < self.max_pages:
            url, depth = self.to_crawl.pop(0)
            
            # Skip if already visited
            if url in self.visited_urls:
                continue
            
            # Skip if max depth exceeded
            if depth > self.max_depth:
                continue
            
            # Mark as visited
            self.visited_urls.add(url)
            
            # Crawl the page
            self.crawl_page(url, depth)
        
        logger.info(f"=== CRAWLER: Finished - {self.pages_crawled} pages, {self.pages_failed} failed ===")
    
    def crawl_page(self, url: str, depth: int):
        """Crawl a single page"""
        logger.info(f"Crawling: {url} (depth={depth})")
        
        try:
            # Fetch page
            start_time = time.time()
            response = self.session.get(
                url,
                timeout=30,
                allow_redirects=True,
                verify=True
            )
            response_time_ms = int((time.time() - start_time) * 1000)
            
            # Check if HTML
            content_type = response.headers.get('Content-Type', '').lower()
            if not any(ct in content_type for ct in ['text/html', 'application/xhtml']):
                logger.debug(f"Skipping non-HTML: {url} ({content_type})")
                return
            
            # Check status code
            if response.status_code >= 400:
                logger.warning(f"HTTP {response.status_code}: {url}")
                self.increment_failed()
                return
            
            # Extract content
            self.extract_and_save(
                url=response.url,  # Use final URL after redirects
                html=response.text,
                status_code=response.status_code,
                response_time_ms=response_time_ms,
                depth=depth,
                headers=response.headers
            )
            
            # Extract links for next depth level
            if depth < self.max_depth:
                self.extract_links(response.text, response.url, depth)
        
        except requests.exceptions.Timeout:
            logger.error(f"Timeout: {url}")
            self.increment_failed()
        
        except requests.exceptions.TooManyRedirects:
            logger.error(f"Too many redirects: {url}")
            self.increment_failed()
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Request error for {url}: {e}")
            self.increment_failed()
        
        except Exception as e:
            logger.error(f"Unexpected error crawling {url}: {e}", exc_info=True)
            self.increment_failed()
    
    def extract_and_save(self, url: str, html: str, status_code: int, 
                         response_time_ms: int, depth: int, headers):
        """Extract page data and save to database"""
        try:
            # Use existing ContentExtractor
            extractor = ContentExtractor(
                html=html,
                url=url,
                response_time_ms=response_time_ms
            )
            
            page_data = extractor.extract_all()
            last_modified = extractor.extract_last_modified(headers)
            
            # Save to database
            page = Page.objects.create(
                crawl_session=self.crawl_session,
                url=page_data['url'],
                title=page_data['title'],
                title_length=page_data['title_length'],
                status_code=status_code,
                content_type=page_data['content_type'],
                word_count=page_data['word_count'],
                sentence_count=page_data['sentence_count'],
                readability_score=page_data['readability_score'],
                meta_description=page_data['meta_description'],
                meta_description_length=page_data['meta_description_length'],
                canonical_url=page_data['canonical_url'],
                h1_count=page_data['h1_count'],
                h2_count=page_data['h2_count'],
                image_count=page_data['image_count'],
                images_with_alt=page_data['images_with_alt'],
                images_without_alt=page_data['images_without_alt'],
                response_time_ms=page_data['response_time_ms'],
                crawl_depth=depth,
                last_modified=last_modified
            )
            
            logger.info(
                f"Saved: {page.url} "
                f"(depth={depth}, words={page.word_count}, title='{page.title[:50]}')"
            )
            
            # Update counters
            self.pages_crawled += 1
            self.crawl_session.pages_crawled = self.pages_crawled
            self.crawl_session.save(update_fields=['pages_crawled'])
        
        except Exception as e:
            logger.error(f"Error saving page {url}: {e}", exc_info=True)
            self.increment_failed()
    
    def extract_links(self, html: str, base_url: str, current_depth: int):
        """Extract links from page and add to crawl queue"""
        try:
            # Use existing LinkExtractor
            link_extractor = LinkExtractor(html, base_url)
            links = link_extractor.extract_links()
            
            # Filter links to same domain
            base_domain = urlparse(base_url).netloc
            
            for link in links:
                # Skip if already visited or queued
                if link in self.visited_urls:
                    continue
                
                # Check if same domain
                link_domain = urlparse(link).netloc
                if link_domain != base_domain and link_domain != self.domain:
                    continue
                
                # Add to queue with next depth
                self.to_crawl.append((link, current_depth + 1))
            
            logger.debug(f"Found {len(links)} links on {base_url}")
        
        except Exception as e:
            logger.error(f"Error extracting links from {base_url}: {e}")
    
    def increment_failed(self):
        """Increment failed page counter"""
        self.pages_failed += 1
        self.crawl_session.pages_failed = self.pages_failed
        self.crawl_session.save(update_fields=['pages_failed'])
    
    def cleanup(self):
        """Clean up resources"""
        self.session.close()


class CrawlerRunner:
    """
    Runs the crawler and handles session state.
    Drop-in replacement for SpiderRunner.
    """
    
    def __init__(self, crawl_session: CrawlSession):
        self.crawl_session = crawl_session
        self.stats = {}
    
    def run(self):
        """Run crawler and update session status"""
        logger.info(f"=== RUNNER: Starting for {self.crawl_session.domain} ===")
        
        crawler = None
        try:
            # Create and run crawler
            crawler = WebCrawler(self.crawl_session)
            crawler.run()
            
            # Cleanup
            crawler.cleanup()
            
            # Update session status
            self.crawl_session.refresh_from_db()
            
            if self.crawl_session.pages_crawled > 0:
                self.crawl_session.mark_completed()
                
                # Create domain lock
                from .models import DomainCrawlLock
                DomainCrawlLock.create_lock(
                    self.crawl_session.created_by,
                    self.crawl_session.domain,
                    self.crawl_session
                )
                
                logger.info(
                    f"Crawl completed: {self.crawl_session.domain} "
                    f"({self.crawl_session.pages_crawled} pages, "
                    f"{self.crawl_session.pages_failed} failed)"
                )
            
            elif self.crawl_session.pages_failed > 0:
                self.crawl_session.mark_failed(
                    f"All {self.crawl_session.pages_failed} pages failed"
                )
            
            else:
                self.crawl_session.mark_failed("No pages were crawled")
            
            # Store stats
            self.stats = {
                'pages_crawled': self.crawl_session.pages_crawled,
                'pages_failed': self.crawl_session.pages_failed,
            }
            
            return self.stats
        
        except Exception as e:
            logger.error(f"Crawler failed: {e}", exc_info=True)
            
            # Cleanup if crawler was created
            if crawler:
                try:
                    crawler.cleanup()
                except:
                    pass
            
            # Mark as failed
            self.crawl_session.refresh_from_db()
            self.crawl_session.mark_failed(str(e))
            
            raise