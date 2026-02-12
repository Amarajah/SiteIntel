"""
Run entire test file with: ./compose.sh exec django python manage.py test crawl
Run content extractor tests with:  ./compose.sh exec django python manage.py test crawl.tests.ContentExtractorTest
Run link extractor tests with:       ./compose.sh exec django python manage.py test crawl.tests.LinkExtractorTest
"""

from django.test import TestCase
from crawl.extractors import ContentExtractor, LinkExtractor

# ----------------------------------------------------------
# Content Extractor Tests
# ----------------------------------------------------------
    
class ContentExtractorTest(TestCase):
    """Test content extraction from HTML"""
    
    def test_extract_basic_content(self):
        """Test extracting content from simple HTML"""
        
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Test Page</title>
            <meta name="description" content="This is a test page">
            <link rel="canonical" href="https://example.com/page">
        </head>
        <body>
            <h1>Main Heading</h1>
            <h2>Sub Heading 1</h2>
            <h2>Sub Heading 2</h2>
            <p>This is a test paragraph with some content. It has multiple sentences. This is the third sentence.</p>
            <img src="image1.jpg" alt="Image 1">
            <img src="image2.jpg">
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com/page")
        data = extractor.extract_all()
        
        self.assertEqual(data['title'], 'Test Page')
        self.assertEqual(data['h1_count'], 1)
        self.assertEqual(data['h2_count'], 2)
        self.assertEqual(data['meta_description'], 'This is a test page')
        self.assertEqual(data['canonical_url'], 'https://example.com/page')
        self.assertEqual(data['image_count'], 2)
        self.assertEqual(data['images_with_alt'], 1)
        self.assertEqual(data['images_without_alt'], 1)
        self.assertGreater(data['word_count'], 0)
        self.assertGreater(data['sentence_count'], 0)
    
    def test_missing_title(self):
        """Test page with no title tag"""
        
        html = """
        <html>
        <head></head>
        <body>
            <p>Page with no title</p>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com/no-title")
        data = extractor.extract_all()
        
        # Should return empty string, not crash
        self.assertEqual(data['title'], '')
        self.assertEqual(data['title_length'], 0)
    
    def test_missing_meta_description(self):
        """Test page with no meta description"""
        
        html = """
        <html>
        <head>
            <title>No Meta</title>
        </head>
        <body>
            <p>Page with no meta description</p>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com/no-meta")
        data = extractor.extract_all()
        
        # Should return empty string, not crash
        self.assertEqual(data['meta_description'], '')
        self.assertEqual(data['meta_description_length'], 0)
    
    def test_no_images(self):
        """Test page with no images"""
        
        html = """
        <html>
        <head><title>No Images</title></head>
        <body>
            <p>This page has no images at all.</p>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com/no-images")
        data = extractor.extract_all()
        
        self.assertEqual(data['image_count'], 0)
        self.assertEqual(data['images_with_alt'], 0)
        self.assertEqual(data['images_without_alt'], 0)
    
    def test_images_all_with_alt(self):
        """Test page where all images have alt text"""
        
        html = """
        <html>
        <head><title>All Alt</title></head>
        <body>
            <img src="a.jpg" alt="Image A">
            <img src="b.jpg" alt="Image B">
            <img src="c.jpg" alt="Image C">
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        self.assertEqual(data['image_count'], 3)
        self.assertEqual(data['images_with_alt'], 3)
        self.assertEqual(data['images_without_alt'], 0)
    
    def test_images_none_with_alt(self):
        """Test page where no images have alt text"""
        
        html = """
        <html>
        <head><title>No Alt</title></head>
        <body>
            <img src="a.jpg">
            <img src="b.jpg">
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        self.assertEqual(data['image_count'], 2)
        self.assertEqual(data['images_with_alt'], 0)
        self.assertEqual(data['images_without_alt'], 2)
    
    def test_no_headings(self):
        """Test page with no H1 or H2 tags"""
        
        html = """
        <html>
        <head><title>No Headings</title></head>
        <body>
            <p>This page has no heading tags at all.</p>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        self.assertEqual(data['h1_count'], 0)
        self.assertEqual(data['h2_count'], 0)
    
    def test_multiple_h1_tags(self):
        """Test page with multiple H1 tags (common SEO issue)"""
        
        html = """
        <html>
        <head><title>Multiple H1</title></head>
        <body>
            <h1>First H1</h1>
            <h1>Second H1</h1>
            <h1>Third H1</h1>
            <h2>Only one H2</h2>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        self.assertEqual(data['h1_count'], 3)
        self.assertEqual(data['h2_count'], 1)
    
    def test_og_title_fallback(self):
        """Test that og:title is used when no <title> tag exists"""
        
        html = """
        <html>
        <head>
            <meta property="og:title" content="OG Title Here">
        </head>
        <body>
            <p>Page using og:title as fallback</p>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        self.assertEqual(data['title'], 'OG Title Here')
    
    def test_og_description_fallback(self):
        """Test that og:description is used when no meta description exists"""
        
        html = """
        <html>
        <head>
            <meta property="og:description" content="OG Description Here">
        </head>
        <body>
            <p>Page using og:description as fallback</p>
        </body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        self.assertEqual(data['meta_description'], 'OG Description Here')
    
    def test_title_length_calculated(self):
        """Test that title_length is correctly calculated"""
        
        html = """
        <html>
        <head><title>Exactly Twenty Chars</title></head>
        <body><p>Content here</p></body>
        </html>
        """
        
        extractor = ContentExtractor(html, "https://example.com")
        data = extractor.extract_all()
        
        # title_length should match len(title)
        self.assertEqual(data['title_length'], len(data['title']))
    
    def test_response_time_stored(self):
        """Test that response time is passed through correctly"""
        
        html = "<html><head><title>Test</title></head><body><p>Hi</p></body></html>"
        
        extractor = ContentExtractor(html, "https://example.com", response_time_ms=350)
        data = extractor.extract_all()
        
        self.assertEqual(data['response_time_ms'], 350)
    
    def test_empty_html(self):
        """Test that empty HTML doesn't crash the extractor"""
        
        html = ""
        
        extractor = ContentExtractor(html, "https://example.com")
        
        # Should not raise any exception
        try:
            data = extractor.extract_all()
            self.assertEqual(data['title'], '')
            self.assertEqual(data['h1_count'], 0)
            self.assertEqual(data['image_count'], 0)
        except Exception as e:
            self.fail(f"ContentExtractor raised an exception on empty HTML: {e}")

# ----------------------------------------------------------
# Link Extractor Tests
# ----------------------------------------------------------
    
class LinkExtractorTest(TestCase):
    """
    Test link extraction from HTML.
    This is critical - if links aren't extracted correctly,
    the spider won't discover new pages.
    """
    
    def test_extract_basic_links(self):
        """Test that basic internal links are extracted"""
        
        html = """
        <html>
        <body>
            <a href="/about">About</a>
            <a href="/contact">Contact</a>
            <a href="/blog">Blog</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        # All three internal links should be found
        self.assertEqual(len(links), 3)
        self.assertIn("https://example.com/about", links)
        self.assertIn("https://example.com/contact", links)
        self.assertIn("https://example.com/blog", links)
    
    def test_relative_links_converted_to_absolute(self):
        """Test that relative URLs are converted to absolute URLs"""
        
        html = """
        <html>
        <body>
            <a href="/relative-path">Relative</a>
            <a href="also-relative">Also Relative</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com/page/")
        links = extractor.extract_links()
        
        # All links should be absolute (start with https://)
        for link in links:
            self.assertTrue(
                link.startswith("https://"),
                f"Link {link} is not absolute"
            )
    
    def test_external_links_excluded(self):
        """Test that external links (different domain) are NOT included"""
        
        html = """
        <html>
        <body>
            <a href="/internal-page">Internal</a>
            <a href="https://google.com">Google</a>
            <a href="https://facebook.com/page">Facebook</a>
            <a href="https://otherdomain.com">Other</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        # Only internal link should be included
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/internal-page", links)
        
        # External links should NOT be included
        self.assertNotIn("https://google.com", links)
        self.assertNotIn("https://facebook.com/page", links)
    
    def test_fragment_links_excluded(self):
        """Test that fragment-only links (#section) are excluded"""
        
        html = """
        <html>
        <body>
            <a href="#section-1">Section 1</a>
            <a href="#top">Top</a>
            <a href="/real-page">Real Page</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        # Fragment links should be excluded
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/real-page", links)
    
    def test_mailto_links_excluded(self):
        """Test that mailto: links are excluded"""
        
        html = """
        <html>
        <body>
            <a href="mailto:hello@example.com">Email Us</a>
            <a href="/contact">Contact Page</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/contact", links)
    
    def test_tel_links_excluded(self):
        """Test that tel: links are excluded"""
        
        html = """
        <html>
        <body>
            <a href="tel:+1234567890">Call Us</a>
            <a href="/about">About</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/about", links)
    
    def test_javascript_links_excluded(self):
        """Test that javascript: links are excluded"""
        
        html = """
        <html>
        <body>
            <a href="javascript:void(0)">Click Me</a>
            <a href="javascript:doSomething()">Do Something</a>
            <a href="/real-link">Real Link</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/real-link", links)
    
    def test_empty_href_excluded(self):
        """Test that empty href links are excluded"""
        
        html = """
        <html>
        <body>
            <a href="">Empty href</a>
            <a href="  ">Whitespace href</a>
            <a href="/valid">Valid</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/valid", links)
    
    def test_duplicate_links_deduplicated(self):
        """Test that duplicate links appear only once"""
        
        html = """
        <html>
        <body>
            <a href="/about">About</a>
            <a href="/about">About Again</a>
            <a href="/about">About Once More</a>
            <a href="/contact">Contact</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        # /about should appear only once despite 3 links
        self.assertEqual(len(links), 2)
        self.assertIn("https://example.com/about", links)
        self.assertIn("https://example.com/contact", links)
    
    def test_no_links_returns_empty_list(self):
        """Test that page with no links returns empty list"""
        
        html = """
        <html>
        <body>
            <p>This page has no links at all.</p>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        self.assertEqual(links, [])
    
    def test_fragment_removed_from_url(self):
        """Test that fragments are stripped from URLs that have them"""
        
        html = """
        <html>
        <body>
            <a href="/page#section-1">Page with fragment</a>
            <a href="/page#section-2">Same page different section</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        # Both links point to same page, fragment removed
        # Should deduplicate to just one entry
        self.assertEqual(len(links), 1)
        self.assertIn("https://example.com/page", links)
        
        # Fragment should be removed
        for link in links:
            self.assertNotIn("#", link)
    
    def test_absolute_internal_links_included(self):
        """Test that absolute URLs on same domain are included"""
        
        html = """
        <html>
        <body>
            <a href="https://example.com/page1">Page 1 (absolute)</a>
            <a href="https://example.com/page2">Page 2 (absolute)</a>
            <a href="https://other.com/page">Other domain</a>
        </body>
        </html>
        """
        
        extractor = LinkExtractor(html, "https://example.com")
        links = extractor.extract_links()
        
        # Only same-domain absolute links included
        self.assertEqual(len(links), 2)
        self.assertIn("https://example.com/page1", links)
        self.assertIn("https://example.com/page2", links)
