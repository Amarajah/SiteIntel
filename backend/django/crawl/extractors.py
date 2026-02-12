"""
Content extraction utilities.
Extracts text, SEO data, and calculates metrics from HTML.
"""

import os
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
    Extracts and filters internal links from HTML.
    Non-HTML URLs are excluded before they're ever requested.
    """
    
    # File extensions that are never HTML pages
    # These are excluded so they don't count toward page limit
    NON_HTML_EXTENSIONS = {
        # Documents
        '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
        '.odt', '.ods', '.odp', '.rtf', '.txt', '.csv',
        
        # Archives
        '.zip', '.tar', '.gz', '.rar', '.7z', '.bz2',
        
        # Images
        '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg',
        '.ico', '.bmp', '.tiff', '.tif',
        
        # Media
        '.mp3', '.mp4', '.wav', '.avi', '.mov', '.mkv',
        '.wmv', '.flv', '.webm', '.ogg',
        
        # Code / Data
        '.json', '.xml', '.yaml', '.yml', '.js', '.css',
        
        # Executables / Packages
        '.exe', '.dmg', '.pkg', '.deb', '.rpm', '.apk',
        
        # Fonts
        '.woff', '.woff2', '.ttf', '.eot',
    }
    
    def __init__(self, html, base_url):
        self.html = html
        self.base_url = base_url
        self.base_domain = urlparse(base_url).netloc
    
    def is_html_url(self, url):
        """
        Check if a URL points to an HTML page.
        Returns False for any URL with a non-HTML file extension.
        """
        parsed = urlparse(url)
        path = parsed.path.lower()
        
        # Get the file extension
        _, ext = os.path.splitext(path)
        
        # If it has a non-HTML extension, reject it
        if ext in self.NON_HTML_EXTENSIONS:
            return False
        
        return True
    
    def extract_links(self):
        """
        Extract internal HTML links only.
        Non-HTML URLs are filtered out before being returned.
        """
        from bs4 import BeautifulSoup
        from urllib.parse import urljoin, urlparse, urlunparse
        
        soup = BeautifulSoup(self.html, 'lxml')
        links = set()
        
        for tag in soup.find_all('a', href=True):
            href = tag['href'].strip()
            
            # Skip empty, fragment-only, mailto, tel, javascript
            if not href:
                continue
            if href.startswith(('#', 'mailto:', 'tel:', 'javascript:')):
                continue
            
            # Convert to absolute URL
            absolute_url = urljoin(self.base_url, href)
            
            # Remove fragment
            parsed = urlparse(absolute_url)
            clean_url = urlunparse(parsed._replace(fragment=''))
            
            # Skip external domains
            if urlparse(clean_url).netloc != self.base_domain:
                continue
            
            # Skip non-HTML URLs — never even request these
            if not self.is_html_url(clean_url):
                continue
            
            links.add(clean_url)
        
        return list(links)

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