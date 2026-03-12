"Tests for rate limiting utilities"
from django.test import TestCase
# ----------------------------------------------------------
# Rate Limiting Tests
# ----------------------------------------------------------

from django.test import RequestFactory
from django.core.cache import cache
from crawl.rate_limit import (
    get_client_ip,
    check_rate_limit,
    increment_rate_limit,
    check_honeypot,
    format_time_remaining,
)


class RateLimitTest(TestCase):
    """Test rate limiting utilities"""
    
    def setUp(self):
        """Setup request factory and clear cache"""
        self.factory = RequestFactory()
        cache.clear()
    
    def tearDown(self):
        """Clear cache after each test"""
        cache.clear()
    
    def test_get_ip_from_remote_addr(self):
        """Test getting IP from REMOTE_ADDR"""
        request = self.factory.get('/')
        request.META['REMOTE_ADDR'] = '192.168.1.1'
        ip = get_client_ip(request)
        self.assertEqual(ip, '192.168.1.1')
    
    def test_get_ip_from_x_forwarded_for(self):
        """Test getting IP from X-Forwarded-For header"""
        request = self.factory.get('/')
        request.META['HTTP_X_FORWARDED_FOR'] = '10.0.0.1, 192.168.1.1'
        ip = get_client_ip(request)
        self.assertEqual(ip, '10.0.0.1')
    
    def test_first_attempt_allowed(self):
        """Test first attempt is always allowed"""
        request = self.factory.post('/signup/')
        request.META['REMOTE_ADDR'] = '192.168.1.1'
        
        is_allowed, attempts_left, reset_time = check_rate_limit(request, action='signup')
        
        self.assertTrue(is_allowed)
        self.assertGreater(attempts_left, 0)
    
    def test_within_limit_allowed(self):
        """Test attempts within limit are allowed"""
        request = self.factory.post('/signup/')
        request.META['REMOTE_ADDR'] = '192.168.1.1'
        
        increment_rate_limit(request, action='signup')
        increment_rate_limit(request, action='signup')
        
        is_allowed, attempts_left, reset_time = check_rate_limit(request, action='signup')
        self.assertTrue(is_allowed)
        self.assertEqual(attempts_left, 0)  # 3 max - 2 used = 1 left
    
    def test_exceeded_limit_blocked(self):
        """Test exceeding limit blocks requests"""
        request = self.factory.post('/signup/')
        request.META['REMOTE_ADDR'] = '192.168.1.1'
        
        # Make 3 attempts (max)
        for _ in range(3):
            increment_rate_limit(request, action='signup')
        
        is_allowed, attempts_left, reset_time = check_rate_limit(request, action='signup')
        self.assertFalse(is_allowed)
        self.assertEqual(attempts_left, 0)
    
    def test_honeypot_empty_passes(self):
        """Test empty honeypot field passes"""
        request = self.factory.post('/signup/', data={'website': ''})
        is_bot = check_honeypot(request, field_name='website')
        self.assertFalse(is_bot)
    
    def test_honeypot_filled_detected(self):
        """Test filled honeypot field is detected"""
        request = self.factory.post('/signup/', data={'website': 'http://spam.com'})
        is_bot = check_honeypot(request, field_name='website')
        self.assertTrue(is_bot)
    
    def test_format_time_remaining_seconds(self):
        """Test formatting seconds"""
        result = format_time_remaining(45)
        self.assertIn('second', result.lower())
    
    def test_format_time_remaining_minutes(self):
        """Test formatting minutes"""
        result = format_time_remaining(120)
        self.assertIn('minute', result.lower())