"Tests  for crawl API endpoints"
# ----------------------------------------------------------
# API Integration Tests (REST Framework)
# ----------------------------------------------------------

from rest_framework.test import APIClient
from rest_framework import status as http_status
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

from django.contrib.auth import get_user_model

# Import models
from crawl.models import CrawlSession, Page, DomainCrawlLock

User = get_user_model()


class CrawlListAPITest(TestCase):
    """Test GET /api/crawls/ endpoint"""
    
    def setUp(self):
        """Create test user and API client"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
    
    def test_list_crawls_unauthenticated(self):
        """Test listing crawls without authentication fails"""
        response = self.client.get('/api/crawls/')
        self.assertEqual(response.status_code, http_status.HTTP_401_UNAUTHORIZED)
    
    def test_list_crawls_authenticated(self):
        """Test listing crawls with authentication"""
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/crawls/')
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertIn('results', response.data)
    
    def test_list_only_user_crawls(self):
        """Test user only sees their own crawls"""
        other_user = User.objects.create_user(username='other', email='other@test.com')
        
        # Create crawl for authenticated user
        CrawlSession.objects.create(domain='mysite.com', created_by=self.user)
        
        # Create crawl for other user
        CrawlSession.objects.create(domain='othersite.com', created_by=other_user)
        
        self.client.force_authenticate(user=self.user)
        response = self.client.get('/api/crawls/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['domain'], 'mysite.com')
    
    def test_list_crawls_pagination(self):
        """Test crawls are paginated"""
        self.client.force_authenticate(user=self.user)
        
        # Create 25 crawls
        for i in range(25):
            CrawlSession.objects.create(domain=f'site{i}.com', created_by=self.user)
        
        response = self.client.get('/api/crawls/')
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 25)
        self.assertEqual(len(response.data['results']), 20)  # Default page size
    
    def test_list_crawls_ordered_by_created_at(self):
        """Test crawls are ordered by created_at desc (newest first)"""
        self.client.force_authenticate(user=self.user)
        
        crawl1 = CrawlSession.objects.create(domain='first.com', created_by=self.user)
        crawl2 = CrawlSession.objects.create(domain='second.com', created_by=self.user)
        
        response = self.client.get('/api/crawls/')
        
        # Second crawl should be first (most recent)
        self.assertEqual(response.data['results'][0]['domain'], 'second.com')
        self.assertEqual(response.data['results'][1]['domain'], 'first.com')


class CrawlCreateAPITest(TestCase):
    """Test POST /api/crawls/ endpoint"""
    
    def setUp(self):
        """Create test user and API client"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    def test_create_crawl_success(self):
        """Test creating a crawl successfully"""
        data = {
            'domain': 'example.com',
            'max_pages': 50,
            'max_depth': 2
        }
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_201_CREATED)
        self.assertEqual(response.data['domain'], 'example.com')
        self.assertEqual(response.data['status'], 'pending')
        self.assertIn('task_id', response.data)
        self.assertIn('message', response.data)
    
    def test_create_crawl_cleans_domain(self):
        """Test domain is cleaned (removes https://)"""
        data = {'domain': 'https://example.com/'}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_201_CREATED)
        self.assertEqual(response.data['domain'], 'example.com')
    
    def test_create_crawl_without_domain(self):
        """Test creating crawl without domain fails"""
        data = {'max_pages': 50}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_400_BAD_REQUEST)
        self.assertIn('domain', response.data)
    
    def test_create_crawl_unauthenticated(self):
        """Test creating crawl without authentication fails"""
        self.client.force_authenticate(user=None)
        data = {'domain': 'example.com'}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_401_UNAUTHORIZED)
    
    def test_create_crawl_rate_limit(self):
        """Test rate limiting (10 crawls per hour)"""
        # Create 10 crawls
        for i in range(10):
            data = {'domain': f'site{i}.com'}
            response = self.client.post('/api/crawls/', data)
            self.assertEqual(response.status_code, http_status.HTTP_201_CREATED)
        
        # 11th should be rate limited
        data = {'domain': 'site11.com'}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('error', response.data)
        self.assertIn('rate limit', response.data['error'].lower())
    
    def test_create_crawl_domain_locked(self):
        """Test creating crawl for locked domain fails"""
        # Create completed crawl
        completed_crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            status='completed'
        )
        
        # Create lock
        DomainCrawlLock.objects.create(
            user=self.user,
            domain='example.com',
            last_successful_crawl=completed_crawl,
            locked_until=timezone.now() + timedelta(minutes=30)
        )
        
        # Try to create new crawl
        data = {'domain': 'example.com'}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('locked', response.data['error'].lower())
        self.assertIn('existing_crawl_id', response.data)
    
    def test_create_crawl_sets_is_recrawl(self):
        """Test is_recrawl is set when previous crawl exists"""
        # Create first completed crawl
        CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            status='completed'
        )
        
        # Delete any locks to allow recrawl
        DomainCrawlLock.objects.all().delete()
        
        # Create second crawl
        data = {'domain': 'example.com'}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_201_CREATED)
        
        crawl = CrawlSession.objects.get(id=response.data['id'])
        self.assertTrue(crawl.is_recrawl)
    
    def test_create_crawl_default_values(self):
        """Test default values are set correctly"""
        data = {'domain': 'example.com'}
        response = self.client.post('/api/crawls/', data)
        
        self.assertEqual(response.status_code, http_status.HTTP_201_CREATED)
        self.assertEqual(response.data['max_pages'], 50)
        self.assertEqual(response.data['max_depth'], 2)


class CrawlRetrieveAPITest(TestCase):
    """Test GET /api/crawls/{id}/ endpoint"""
    
    def setUp(self):
        """Create test user and crawl"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user
        )
    
    def test_retrieve_crawl_success(self):
        """Test retrieving a crawl"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response.data['domain'], 'example.com')
        self.assertEqual(response.data['id'], str(self.crawl.id))
    
    def test_retrieve_other_user_crawl_fails(self):
        """Test retrieving another user's crawl fails"""
        other_user = User.objects.create_user(username='other', email='other@test.com')
        other_crawl = CrawlSession.objects.create(
            domain='other.com',
            created_by=other_user
        )
        
        response = self.client.get(f'/api/crawls/{other_crawl.id}/')
        
        self.assertEqual(response.status_code, http_status.HTTP_404_NOT_FOUND)
    
    def test_retrieve_nonexistent_crawl(self):
        """Test retrieving non-existent crawl returns 404"""
        fake_uuid = '99999999-9999-9999-9999-999999999999'
        response = self.client.get(f'/api/crawls/{fake_uuid}/')
        self.assertEqual(response.status_code, http_status.HTTP_404_NOT_FOUND)
    
    def test_retrieve_crawl_unauthenticated(self):
        """Test retrieving crawl without authentication fails"""
        self.client.force_authenticate(user=None)
        response = self.client.get(f'/api/crawls/{self.crawl.id}/')
        self.assertEqual(response.status_code, http_status.HTTP_401_UNAUTHORIZED)


class CrawlDeleteAPITest(TestCase):
    """Test DELETE /api/crawls/{id}/ endpoint"""
    
    def setUp(self):
        """Create test user and crawl"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
    
    def test_delete_crawl_success(self):
        """Test deleting a crawl"""
        crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user
        )
        
        response = self.client.delete(f'/api/crawls/{crawl.id}/')
        
        self.assertEqual(response.status_code, http_status.HTTP_204_NO_CONTENT)
        self.assertFalse(CrawlSession.objects.filter(id=crawl.id).exists())
    
    def test_delete_other_user_crawl_fails(self):
        """Test deleting another user's crawl fails"""
        other_user = User.objects.create_user(username='other', email='other@test.com')
        crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=other_user
        )
        
        response = self.client.delete(f'/api/crawls/{crawl.id}/')
        
        self.assertEqual(response.status_code, http_status.HTTP_404_NOT_FOUND)
        self.assertTrue(CrawlSession.objects.filter(id=crawl.id).exists())


class CrawlInsightsAPITest(TestCase):
    """Test GET /api/crawls/{id}/insights/ endpoint"""
    
    def setUp(self):
        """Create test user and crawl with AI analysis"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            status='completed',
            classification_status='completed',
            opportunity_status='completed',
            executive_summary='Test summary with average quality score of 85/100',
            opportunities=[
                {
                    'title': 'Test Opportunity',
                    'impact': 'high',
                    'effort': 'low',
                    'affected_pages': 5,
                    'percentage': 25,
                    'recommendation': 'Fix this issue'
                }
            ]
        )
        
        # Create classified page
        Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            title='Test Page',
            status_code=200,
            quality_score=85,
            seo_issues=['missing_alt_text'],
            classified_at=timezone.now()
        )
    
    def test_get_insights_success(self):
        """Test getting insights for completed crawl"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/insights/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response.data['classification_status'], 'completed')
        self.assertEqual(response.data['opportunity_status'], 'completed')
        self.assertIn('classified_pages', response.data)
        self.assertIn('opportunities', response.data)
        self.assertIn('executive_summary', response.data)
    
    def test_insights_returns_classified_pages(self):
        """Test insights includes classified pages"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/insights/')
        
        self.assertEqual(len(response.data['classified_pages']), 1)
        self.assertEqual(response.data['total_classified'], 1)
        self.assertEqual(response.data['classified_pages'][0]['quality_score'], 85)
    
    def test_insights_returns_opportunities(self):
        """Test insights includes opportunities"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/insights/')
        
        self.assertEqual(len(response.data['opportunities']), 1)
        self.assertEqual(response.data['total_opportunities'], 1)
        self.assertEqual(response.data['opportunities'][0]['title'], 'Test Opportunity')
    
    def test_insights_incomplete_classification(self):
        """Test insights for crawl with incomplete classification"""
        incomplete_crawl = CrawlSession.objects.create(
            domain='incomplete.com',
            created_by=self.user,
            status='completed',
            classification_status='pending'
        )
        
        response = self.client.get(f'/api/crawls/{incomplete_crawl.id}/insights/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response.data['classification_status'], 'pending')
        self.assertEqual(len(response.data['classified_pages']), 0)
        self.assertIn('classification_message', response.data)


class CrawlPagesAPITest(TestCase):
    """Test GET /api/crawls/{id}/pages/ endpoint"""
    
    def setUp(self):
        """Create test user, crawl, and pages"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user
        )
        
        # Create multiple pages
        for i in range(25):
            Page.objects.create(
                crawl_session=self.crawl,
                url=f'https://example.com/page{i}',
                status_code=200,
                word_count=300 + (i * 10)
            )
    
    def test_get_pages_success(self):
        """Test getting pages for a crawl"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/pages/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertIn('results', response.data)
        self.assertEqual(response.data['count'], 25)
    
    def test_pages_pagination(self):
        """Test pages are paginated"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/pages/')
        
        self.assertEqual(len(response.data['results']), 20)  # Default page size
        self.assertIn('next', response.data)
    
    def test_filter_pages_by_status_code(self):
        """Test filtering pages by status code"""
        # Create a 404 page
        Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/404',
            status_code=404
        )
        
        response = self.client.get(f'/api/crawls/{self.crawl.id}/pages/?status_code=404')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['status_code'], 404)
    
    def test_filter_pages_by_word_count(self):
        """Test filtering pages by minimum word count"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/pages/?min_words=400')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        # Should return pages with word_count >= 400
        for page in response.data['results']:
            self.assertGreaterEqual(page['word_count'], 400)


class ShareCrawlAPITest(TestCase):
    """Test GET /api/crawls/share/{token}/ endpoint"""
    
    def setUp(self):
        """Create test user and completed crawl"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            status='completed',
            classification_status='completed',
            executive_summary='Test summary with average quality score of 85/100'
        )
        
        Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200,
            quality_score=85,
            classified_at=timezone.now()
        )
    
    def test_get_shared_crawl_success(self):
        """Test getting shared crawl without authentication"""
        response = self.client.get(f'/api/crawls/share/{self.crawl.share_token}/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertIn('crawl', response.data)
        self.assertIn('insights', response.data)
        self.assertIn('pages', response.data)
        self.assertEqual(response.data['crawl']['domain'], 'example.com')
    
    def test_get_shared_crawl_invalid_token(self):
        """Test getting shared crawl with invalid token"""
        response = self.client.get('/api/crawls/share/invalid-token-12345/')
        
        self.assertEqual(response.status_code, http_status.HTTP_404_NOT_FOUND)
    
    def test_shared_crawl_includes_insights(self):
        """Test shared crawl includes insights data"""
        response = self.client.get(f'/api/crawls/share/{self.crawl.share_token}/')
        
        self.assertEqual(response.data['insights']['classification_status'], 'completed')
        self.assertIn('classified_pages', response.data['insights'])
    
    def test_shared_crawl_no_authentication_required(self):
        """Test shared crawl can be accessed without authentication"""
        # Explicitly don't authenticate
        self.client.force_authenticate(user=None)
        
        response = self.client.get(f'/api/crawls/share/{self.crawl.share_token}/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)


class ExportPDFAPITest(TestCase):
    """Test GET /api/crawls/{id}/export-pdf/ endpoint"""
    
    def setUp(self):
        """Create test user and completed crawl"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)
        
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=self.user,
            status='completed',
            classification_status='completed',
            opportunity_status='completed',
            executive_summary='Test summary with average quality score of 85/100',
            opportunities=[{'title': 'Test', 'impact': 'high'}]
        )
        
        Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200,
            quality_score=85,
            seo_issues=['missing_alt_text'],
            classified_at=timezone.now()
        )
    
    def test_export_pdf_success(self):
        """Test exporting PDF for completed crawl"""
        response = self.client.get(f'/api/crawls/{self.crawl.id}/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertIn('siteintel-report', response['Content-Disposition'])
    
    def test_export_pdf_incomplete_crawl(self):
        """Test exporting PDF for incomplete crawl fails"""
        incomplete_crawl = CrawlSession.objects.create(
            domain='incomplete.com',
            created_by=self.user,
            status='pending'
        )
        
        response = self.client.get(f'/api/crawls/{incomplete_crawl.id}/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
    
    def test_export_pdf_unauthenticated(self):
        """Test exporting PDF without authentication fails"""
        self.client.force_authenticate(user=None)
        response = self.client.get(f'/api/crawls/{self.crawl.id}/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_401_UNAUTHORIZED)
    
    def test_export_pdf_other_user_crawl(self):
        """Test exporting PDF for another user's crawl fails"""
        other_user = User.objects.create_user(username='other', email='other@test.com')
        other_crawl = CrawlSession.objects.create(
            domain='other.com',
            created_by=other_user,
            status='completed',
            classification_status='completed'
        )
        
        response = self.client.get(f'/api/crawls/{other_crawl.id}/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_404_NOT_FOUND)


class PublicPDFExportAPITest(TestCase):
    """Test GET /api/crawls/share/{token}/export-pdf/ endpoint"""
    
    def setUp(self):
        """Create completed crawl with share token"""
        self.client = APIClient()
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.crawl = CrawlSession.objects.create(
            domain='example.com',
            created_by=user,
            status='completed',
            classification_status='completed',
            executive_summary='Test summary with average quality score of 85/100'
        )
        
        Page.objects.create(
            crawl_session=self.crawl,
            url='https://example.com/page1',
            status_code=200,
            quality_score=85,
            classified_at=timezone.now()
        )
    
    def test_export_public_pdf_success(self):
        """Test exporting PDF via share link"""
        response = self.client.get(f'/api/crawls/share/{self.crawl.share_token}/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/pdf')
    
    def test_export_public_pdf_no_authentication_required(self):
        """Test public PDF export works without authentication"""
        # Explicitly don't authenticate
        self.client.force_authenticate(user=None)
        
        response = self.client.get(f'/api/crawls/share/{self.crawl.share_token}/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_200_OK)
    
    def test_export_public_pdf_invalid_token(self):
        """Test exporting PDF with invalid token fails"""
        response = self.client.get('/api/crawls/share/invalid-token/export-pdf/')
        
        self.assertEqual(response.status_code, http_status.HTTP_404_NOT_FOUND)