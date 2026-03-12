"""
Unit tests for crawl models
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from crawl.models import CrawlSession, Page, DomainCrawlLock
from datetime import timedelta
from django.utils import timezone

User = get_user_model()

# ----------------------------------------------------------
# Model Tests (Django ORM)
# ----------------------------------------------------------

class CrawlSessionModelTest(TestCase):
    """Test CrawlSession model"""
    
    def setUp(self):
        """Create test user for all tests"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
    
    def test_create_crawl_session(self):
        """Test creating a basic crawl session"""
        crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            max_pages=50,
            max_depth=2
        )
        self.assertEqual(crawl.domain, 'example.com')
        self.assertEqual(crawl.created_by, self.user)
        self.assertEqual(crawl.status, 'pending')
    
    def test_share_token_auto_generated(self):
        """Test share_token is automatically generated"""
        crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user
        )
        self.assertIsNotNone(crawl.share_token)
        self.assertGreater(len(crawl.share_token), 10)
    
    def test_share_token_is_unique(self):
        """Test each crawl gets unique share token"""
        crawl1 = CrawlSession.objects.create(domain='site1.com', created_by=self.user)
        crawl2 = CrawlSession.objects.create(domain='site2.com', created_by=self.user)
        self.assertNotEqual(crawl1.share_token, crawl2.share_token)
    
    def test_default_classification_status(self):
        """Test default classification_status is 'not_started'"""
        crawl = CrawlSession.objects.create(domain='example.com', created_by=self.user)
        self.assertEqual(crawl.classification_status, 'not_started')
    
    def test_is_recrawl_defaults_to_false(self):
        """Test is_recrawl defaults to False"""
        crawl = CrawlSession.objects.create(domain='example.com', created_by=self.user)
        self.assertFalse(crawl.is_recrawl)
    
    def test_previous_crawl_relationship(self):
        """Test previous_crawl relationship"""
        crawl1 = CrawlSession.objects.create(domain='example.com', created_by=self.user)
        crawl2 = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            is_recrawl=True,
            previous_crawl=crawl1
        )
        self.assertEqual(crawl2.previous_crawl, crawl1)
    
    def test_opportunities_json_field(self):
        """Test opportunities JSONField"""
        crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            opportunities=[
                {'title': 'Test Opp', 'impact': 'high'}
            ]
        )
        self.assertEqual(len(crawl.opportunities), 1)
        self.assertEqual(crawl.opportunities[0]['title'], 'Test Opp')
    
    def test_pages_crawled_defaults_to_zero(self):
        """Test pages_crawled defaults to 0"""
        crawl = CrawlSession.objects.create(domain='example.com', created_by=self.user)
        self.assertEqual(crawl.pages_crawled, 0)
    
    def test_update_pages_crawled(self):
        """Test updating pages_crawled"""
        crawl = CrawlSession.objects.create(domain='example.com', created_by=self.user)
        crawl.pages_crawled = 25
        crawl.save()
        crawl.refresh_from_db()
        self.assertEqual(crawl.pages_crawled, 25)


class PageModelTest(TestCase):
    """Test Page model"""
    
    def setUp(self):
        """Create test user and crawl session"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user
        )
    
    def test_create_page(self):
        """Test creating a page"""
        page = Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            title='Test Page',
            status_code=200,
            word_count=500
        )
        self.assertEqual(page.url, 'https://example.com/page1')
        self.assertEqual(page.status_code, 200)
    
    def test_page_belongs_to_crawl(self):
        """Test page relationship to crawl session"""
        page = Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200
        )
        self.assertEqual(page.crawl_session, self.crawl)
    
    def test_quality_score_null_by_default(self):
        """Test quality_score is null before classification"""
        page = Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200  
        )
        self.assertIsNone(page.quality_score)
    
    def test_set_quality_score(self):
        """Test setting quality score"""
        page = Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200  
        )
        page.quality_score = 85
        page.save()
        page.refresh_from_db()
        self.assertEqual(page.quality_score, 85)
    
    def test_seo_issues_array(self):
        """Test seo_issues ArrayField"""
        page = Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200,  
            seo_issues=['missing_alt_text', 'thin_content']
        )
        self.assertEqual(len(page.seo_issues), 2)
        self.assertIn('missing_alt_text', page.seo_issues)
    
    def test_multiple_pages_per_crawl(self):
        """Test multiple pages can belong to one crawl"""
        Page.objects.create(crawl_session=self.crawl, url='https://example.com/page1', status_code=200)
        Page.objects.create(crawl_session=self.crawl, url='https://example.com/page2', status_code=200)
        self.assertEqual(self.crawl.pages.count(), 2)


class DomainCrawlLockTest(TestCase):
    """Test DomainCrawlLock model"""
    
    def setUp(self):
        """Create test user and completed crawl"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            status='completed'
        )
    
    def test_create_domain_lock(self):
        """Test creating a domain lock"""
        locked_until = timezone.now() + timedelta(minutes=30)
        lock = DomainCrawlLock.objects.create(
            user=self.user,
            domain='example.com',
            last_successful_crawl=self.crawl,
            locked_until=locked_until
        )
        self.assertEqual(lock.domain, 'example.com')
        self.assertEqual(lock.user, self.user)
    
    def test_check_lock_when_locked(self):
        """Test check_lock returns True when domain is locked"""
        locked_until = timezone.now() + timedelta(minutes=30)
        DomainCrawlLock.objects.create(
            user=self.user,
            domain='example.com',
            last_successful_crawl=self.crawl,
            locked_until=locked_until
        )
        
        is_locked, lock = DomainCrawlLock.check_lock(self.user, 'example.com')
        self.assertTrue(is_locked)
        self.assertIsNotNone(lock)
    
    def test_check_lock_when_not_locked(self):
        """Test check_lock returns False when domain is not locked"""
        is_locked, lock = DomainCrawlLock.check_lock(self.user, 'unlocked.com')
        self.assertFalse(is_locked)
        self.assertIsNone(lock)
    
    def test_check_lock_when_expired(self):
        """Test check_lock returns False when lock has expired"""
        expired_time = timezone.now() - timedelta(minutes=5)
        DomainCrawlLock.objects.create(
            user=self.user,
            domain='example.com',
            last_successful_crawl=self.crawl,
            locked_until=expired_time
        )
        
        is_locked, lock = DomainCrawlLock.check_lock(self.user, 'example.com')
        self.assertFalse(is_locked)
    
    def test_check_lock_different_user(self):
        """Test lock only applies to specific user"""
        other_user = User.objects.create_user(username='other', email='other@test.com')
        locked_until = timezone.now() + timedelta(minutes=30)
        DomainCrawlLock.objects.create(
            user=self.user,
            domain='example.com',
            last_successful_crawl=self.crawl,
            locked_until=locked_until
        )
        
        is_locked, lock = DomainCrawlLock.check_lock(other_user, 'example.com')
        self.assertFalse(is_locked)
