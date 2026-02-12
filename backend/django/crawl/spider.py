"""
Scrapy spider for crawling websites.
Extracts content and saves to database.
"""

import scrapy
import time
from asgiref.sync import sync_to_async
from playwright.sync_api import sync_playwright

from .extractors import ContentExtractor, LinkExtractor, is_javascript_heavy
from .models import CrawlSession, Page

SPIDERSETTINGS = {
    'USER_AGENT': 'Mozilla/5.0 (compatible; SiteIntel/1.0)',
    'ROBOTSTXT_OBEY': True,
    'CONCURRENT_REQUESTS': 16,
    'DOWNLOAD_DELAY': 0.5,
    'CONCURRENT_REQUESTS_PER_DOMAIN': 8,
    'COOKIES_ENABLED': False,
    'TELNETCONSOLE_ENABLED': False,
    'LOG_LEVEL': 'INFO',
    'TWISTED_REACTOR': 'twisted.internet.asyncioreactor.AsyncioSelectorReactor',
    'DOWNLOADER_MIDDLEWARES': {
        'scrapy.downloadermiddlewares.useragent.UserAgentMiddleware': None,
        'scrapy.downloadermiddlewares.retry.RetryMiddleware': None,
    }
}


class WebCrawlerSpider(scrapy.Spider):
    """
    Spider that crawls a domain and extracts content.
    Uses Scrapy by default, falls back to Playwright for JS-heavy sites.
    """
    
    name = 'webcrawler'
    
    def __init__(self, crawl_session_id, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Store ID only - load session inside async methods
        self.crawl_session_id = crawl_session_id
        self.crawl_session = None
        
        # These get set after session loads
        self.start_url = None
        self.allowed_domains_list = []
        self.max_pages = 50
        self.max_depth = 2
        
        # Tracking
        self.pages_crawled = 0
        self.pages_failed = 0
        self.visited_urls = set()
    
    async def start(self):
        """
        Loads crawl session and starts crawling.
        """
        
        # Load crawl session from DB (wrapped in sync_to_async)
        self.crawl_session = await sync_to_async(
            CrawlSession.objects.get
        )(id=self.crawl_session_id)
        
        # Set configuration from session
        self.start_url = f"https://{self.crawl_session.domain}"
        self.allowed_domains_list = [self.crawl_session.domain]
        self.max_pages = self.crawl_session.max_pages
        self.max_depth = self.crawl_session.max_depth
        
        # Yield the first request
        yield scrapy.Request(
            self.start_url,
            callback=self.parse,
            errback=self.errback_handler,
            meta={'depth': 0, 'start_time': time.time()}
        )

    async def parse(self, response):
        """
        Parse page and extract content.
        Decide whether to use Scrapy or Playwright.
        """
        # Guard — exit immediately if spider is already closing
        if self.crawler.engine is None or not self.crawler.engine.running:
            return
        
        # Calculate response time
        start_time = response.meta.get('start_time', time.time())
        response_time_ms = int((time.time() - start_time) * 1000)
        current_depth = response.meta.get('depth', 0)
        
        # Skip if already visited
        if response.url in self.visited_urls:
            return
        
        self.visited_urls.add(response.url)

        # Skip non-HTML responses by Content-Type
        # This catches URLs with no extension that serve non-HTML content
        content_type = response.headers.get('Content-Type', b'').decode('utf-8', errors='ignore').lower()
        if not any(ct in content_type for ct in ['text/html', 'application/xhtml']):
            self.logger.debug(f"Skipping non-HTML response: {response.url} ({content_type})")
            return
        
        # Close spider immediately when limit is hit
        if self.pages_crawled >= self.max_pages:
            self.logger.info(f"Reached max pages limit: {self.max_pages}. Closing spider.")
            await self.crawler.engine.close_spider(self, 'max_pages_reached')
            return
        
        # Check if page needs JavaScript rendering
        if is_javascript_heavy(response.text):
            self.logger.info(f"JS-heavy page detected, using Playwright: {response.url}")
            await self.parse_with_playwright(response.url, current_depth)
        else:
            await self.parse_with_scrapy(response, current_depth, response_time_ms)
        
        # Only follow links if we haven't reached max depth
        if current_depth < self.max_depth:
            link_extractor = LinkExtractor(response.text, response.url)
            links = link_extractor.extract_links()

            for link in links:
                if link not in self.visited_urls:
                    # Schedule request regardless of pages_crawled
                    yield scrapy.Request(
                        link,
                        callback=self.parse,
                        errback=self.errback_handler,
                        meta={'depth': current_depth + 1, 'start_time': time.time()}
                    )

    async def parse_with_scrapy(self, response, depth, response_time_ms):
        """Parse page using Scrapy (fast, for static content)"""
        
        try:
            # Extract content (CPU-bound, no DB calls yet)
            extractor = ContentExtractor(
                html=response.text,
                url=response.url,
                response_time_ms=response_time_ms
            )
            
            page_data = extractor.extract_all()
            last_modified = extractor.extract_last_modified(response.headers)
            
            # Save to DB (wrapped in sync_to_async)
            await self.save_page(
                page_data=page_data,
                status_code=response.status,
                depth=depth,
                last_modified=last_modified
            )
            
        except Exception as e:
            self.logger.error(f"Error parsing {response.url}: {str(e)}")
            await self.increment_failed()
    
    async def parse_with_playwright(self, url, depth):
        """Parse page using Playwright (slower, for JS-heavy content)"""
        
        try:
            start_time = time.time()
            
            # Run Playwright in a thread (it's sync)
            def run_playwright():
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    page = browser.new_page()
                    response = page.goto(url, wait_until='networkidle')
                    html = page.content()
                    status = response.status
                    browser.close()
                    return html, status
            
            # Execute in thread pool (keeps async loop unblocked)
            import asyncio
            loop = asyncio.get_event_loop()
            html, status_code = await loop.run_in_executor(None, run_playwright)
            
            response_time_ms = int((time.time() - start_time) * 1000)
            
            # Extract content
            extractor = ContentExtractor(
                html=html,
                url=url,
                response_time_ms=response_time_ms
            )
            
            page_data = extractor.extract_all()
            
            # Save to DB
            await self.save_page(
                page_data=page_data,
                status_code=status_code,
                depth=depth,
                last_modified=None
            )
            
        except Exception as e:
            self.logger.error(f"Error with Playwright for {url}: {str(e)}")
            await self.increment_failed()
    
    async def save_page(self, page_data, status_code, depth, last_modified=None):
        """
        Save page to database.
        All ORM calls wrapped in sync_to_async.
        """
        
        try:
            # Wrap Page.objects.create in sync_to_async
            @sync_to_async
            def create_page():
                return Page.objects.create(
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
            
            page = await create_page()
            
            self.logger.info(
                f"Saved page: {page.url} "
                f"(depth={depth}, words={page.word_count})"
            )
            
            # Update counter
            self.pages_crawled += 1
            
            # Update session in DB
            @sync_to_async
            def update_session():
                self.crawl_session.pages_crawled = self.pages_crawled
                self.crawl_session.save(update_fields=['pages_crawled'])
            
            await update_session()
            
        except Exception as e:
            self.logger.error(f"Error saving page {page_data['url']}: {str(e)}")
            await self.increment_failed()
    
    async def increment_failed(self):
        """Increment failed page counter and update DB"""
        self.pages_failed += 1
        
        @sync_to_async
        def update_session():
            self.crawl_session.pages_failed = self.pages_failed
            self.crawl_session.save(update_fields=['pages_failed'])
        
        await update_session()
    
    def errback_handler(self, failure):
        """Handle request failures"""
        self.logger.error(f"Request failed: {failure.request.url}")
        self.pages_failed += 1


class SpiderRunner:
    """
    Runs the spider via a subprocess management command.
    Fresh process each time = fresh Twisted reactor = no ReactorNotRestartable.
    """
    
    def __init__(self, crawl_session):
        self.crawl_session = crawl_session
        self.stats = {}
    
    def run(self):
        """Run spider subprocess and return stats"""
        import subprocess, sys, json
        
        try:
            result = subprocess.run(
                [sys.executable, 'manage.py', 'run_spider', str(self.crawl_session.id)],
                cwd='/app',
                capture_output=True,
                text=True,
                timeout=300
            )
            
            # Forward subprocess output to current process logs
            if result.stdout:
                for line in result.stdout.splitlines():
                    if line.startswith('STATS_JSON:'):
                        self.stats = json.loads(line.replace('STATS_JSON:', ''))
                    else:
                        print(line)
            if result.stderr:
                print(result.stderr)
            
            # Update session status
            self.crawl_session.refresh_from_db()
            
            if self.crawl_session.pages_crawled > 0:
                self.crawl_session.mark_completed()
                from .models import DomainCrawlLock
                DomainCrawlLock.create_lock(
                    self.crawl_session.created_by,
                    self.crawl_session.domain,
                    self.crawl_session
                )
            elif self.crawl_session.pages_failed > 0:
                self.crawl_session.mark_failed(
                    f"All {self.crawl_session.pages_failed} pages failed"
                )
            else:
                self.crawl_session.mark_failed("No pages were crawled")
            
            return self.stats
            
        except subprocess.TimeoutExpired:
            self.crawl_session.mark_failed("Crawl timed out after 5 minutes")
            raise
        except Exception as e:
            self.crawl_session.refresh_from_db()
            self.crawl_session.mark_failed(str(e))
            raise