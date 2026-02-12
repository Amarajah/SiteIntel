"""
Content extraction utilities.
Extracts text, SEO data, and calculates metrics from HTML.
"""

import trafilatura
import textstat
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import re


class ContentExtractor:
    """
    Extracts content and SEO data from HTML.
    Calculates metrics without storing the full text.
    """
    
    def __init__(self, html, url, response_time_ms=0, response_headers=None):
        self.html = html
        self.url = url
        self.response_time_ms = response_time_ms
        self.response_headers = response_headers or {}
        self.soup = BeautifulSoup(html, 'lxml')
        self._text = None  # Cache extracted text
    
    @property
    def text(self):
        """Extract clean text using Trafilatura (lazy load)"""
        if self._text is None:
            self._text = trafilatura.extract(
                self.html,
                include_comments=False,
                include_tables=True,
                no_fallback=False
            ) or ""
        return self._text
    
    def extract_all(self):
        """
        Extract all page data.
        Returns dict with all metrics (NO text/html stored).
        """
        
        # Get text for calculations (not stored)
        text = self.text
        
        # Basic page info
        title = self.extract_title()
        meta_description = self.extract_meta_description()
        
        # Calculate content metrics
        word_count = self.calculate_word_count(text)
        sentence_count = self.calculate_sentence_count(text)
        readability_score = self.calculate_readability(text)
        
        # SEO data
        h1_count = self.count_h1_tags()
        h2_count = self.count_h2_tags()
        canonical_url = self.extract_canonical_url()
        
        # Image analysis
        image_data = self.analyze_images()
        
        # Content type
        content_type = self.detect_content_type()
        
        return {
            # Basic info
            'url': self.url,
            'title': title,
            'title_length': len(title) if title else 0,
            'content_type': content_type,
            'response_time_ms': self.response_time_ms,
            
            # Content metrics
            'word_count': word_count,
            'sentence_count': sentence_count,
            'readability_score': readability_score,
            
            # SEO
            'meta_description': meta_description,
            'meta_description_length': len(meta_description) if meta_description else 0,
            'canonical_url': canonical_url,
            'h1_count': h1_count,
            'h2_count': h2_count,
            
            # Images
            'image_count': image_data['total'],
            'images_with_alt': image_data['with_alt'],
            'images_without_alt': image_data['without_alt'],
        }
    
    def extract_title(self):
        """Extract page title"""
        title_tag = self.soup.find('title')
        if title_tag:
            return title_tag.get_text().strip()
        
        # Fallback to og:title
        og_title = self.soup.find('meta', property='og:title')
        if og_title:
            return og_title.get('content', '').strip()
        
        return ""
    
    def extract_meta_description(self):
        """Extract meta description"""
        meta_desc = self.soup.find('meta', attrs={'name': 'description'})
        if meta_desc:
            return meta_desc.get('content', '').strip()
        
        # Fallback to og:description
        og_desc = self.soup.find('meta', property='og:description')
        if og_desc:
            return og_desc.get('content', '').strip()
        
        return ""
    
    def extract_canonical_url(self):
        """Extract canonical URL"""
        canonical = self.soup.find('link', rel='canonical')
        if canonical:
            href = canonical.get('href', '')
            if href:
                # Make absolute URL
                return urljoin(self.url, href)
        return None
    
    def count_h1_tags(self):
        """Count H1 tags"""
        return len(self.soup.find_all('h1'))
    
    def count_h2_tags(self):
        """Count H2 tags"""
        return len(self.soup.find_all('h2'))
    
    def analyze_images(self):
        """
        Analyze images on page.
        Returns: {total, with_alt, without_alt}
        """
        images = self.soup.find_all('img')
        total = len(images)
        
        with_alt = 0
        without_alt = 0
        
        for img in images:
            alt = img.get('alt', '').strip()
            if alt:
                with_alt += 1
            else:
                without_alt += 1
        
        return {
            'total': total,
            'with_alt': with_alt,
            'without_alt': without_alt
        }
    
    def calculate_word_count(self, text):
        """Calculate word count from text"""
        if not text:
            return 0
        words = text.split()
        return len(words)
    
    def calculate_sentence_count(self, text):
        """Calculate sentence count from text"""
        if not text:
            return 0
        # Count periods, exclamation marks, and question marks
        sentences = re.split(r'[.!?]+', text)
        # Filter out empty strings
        sentences = [s for s in sentences if s.strip()]
        return len(sentences)
    
    def calculate_readability(self, text):
        """
        Calculate Flesch Reading Ease score.
        Score: 0-100 (higher = easier to read)
        """
        if not text or len(text.split()) < 10:
            return None
        
        try:
            score = textstat.flesch_reading_ease(text)
            return round(score, 2)
        except:
            return None
    
    def detect_content_type(self):
        """
        Detect content type using HTTP headers first,
        then fallback to HTML meta tag.
        """

        # Check HTTP response headers first (if available)
        if self.response_headers:
            content_type = self.response_headers.get("Content-Type")
            if content_type:
                return content_type.split(";")[0].strip()

        # Fallback: Check meta http-equiv tag
        if hasattr(self, "soup") and self.soup:
            meta = self.soup.find("meta", attrs={"http-equiv": lambda x: x and x.lower() == "content-type"})
            if meta:
                content = meta.get("content", "")
                if content:
                    return content.split(";")[0].strip()

        # Fallback default
        return "unknown"
    
    def extract_last_modified(self, response_headers):
        """
        Extract Last-Modified date from response headers.
        Pass response.headers from Scrapy.
        """
        last_modified = response_headers.get('Last-Modified')
        if last_modified:
            # Parse HTTP date format
            from email.utils import parsedate_to_datetime
            try:
                return parsedate_to_datetime(last_modified.decode('utf-8'))
            except:
                pass
        return None


class LinkExtractor:
    """
    Extracts and filters links from HTML.
    Used by spider to discover new pages.
    """
    
    def __init__(self, html, base_url):
        self.html = html
        self.base_url = base_url
        self.soup = BeautifulSoup(html, 'lxml')
        self.base_domain = urlparse(base_url).netloc.lower().lstrip("www.")
    
    def extract_links(self):
        """
        Extract all valid internal links from page.
        Returns list of absolute URLs.
        """
        links = set()
        
        for a_tag in self.soup.find_all('a', href=True):
            href = a_tag['href'].strip()
            
            # Skip empty, javascript, mailto, tel links
            if not href or href.startswith(('#', 'javascript:', 'mailto:', 'tel:')):
                continue
            
            # Make absolute URL
            absolute_url = urljoin(self.base_url, href)
            
            # Only keep same-domain links
            if self.is_same_domain(absolute_url):
                # Clean URL (remove fragments)
                clean_url = self.clean_url(absolute_url)
                links.add(clean_url)
        
        return list(links)
    
    def is_same_domain(self, url):
        """Check if URL is on same domain"""
        parsed = urlparse(url)
        parsed_domain = parsed.netloc.lower().lstrip("www.")
        return parsed_domain == self.base_domain or parsed_domain.endswith("." + self.base_domain)
    
    def clean_url(self, url):
        """Remove URL fragments and normalize"""
        parsed = urlparse(url)
        # Remove fragment (#section)
        path = parsed.path.rstrip("/") or "/"
        clean = f"{parsed.scheme}://{parsed.netloc}{path}"

        if parsed.query:
            clean += f"?{parsed.query}"
        return clean


def is_javascript_heavy(html):
    """
    Detect if page is JavaScript-heavy (needs Playwright).
    
    Heuristics:
    - Has React/Vue/Angular indicators
    - Body is empty but has <script> tags
    - Has single-page-app patterns
    """
    soup = BeautifulSoup(html, 'lxml')
    
    # Check for SPA frameworks
    spa_indicators = [
        'data-reactroot',
        'data-react-helmet',
        'ng-app',
        'ng-version',
        'v-cloak',
        '__NUXT__',
        '__NEXT_DATA__'
    ]
    
    html_str = str(html)
    for indicator in spa_indicators:
        if indicator in html_str:
            return True
    
    # Check if body is mostly empty but has scripts
    body = soup.find('body')
    if body:
        # Get text content (excluding scripts)
        for script in body.find_all('script'):
            script.decompose()
        
        text = body.get_text().strip()
        scripts = soup.find_all('script')
        
        # If very little text but many scripts, probably JS-heavy
        if len(text) < 100 and len(scripts) > 3:
            return True
    
    return False