from uuid6 import uuid7
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
import secrets

class CrawlSession(models.Model):
    """
    Represents a single crawl session for a domain.
    Tracks the overall progress and status of the crawl.
    """
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('crawling', 'Crawling'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('completed_with_errors', 'Completed with Errors'),
    ]
    
    # Identity
    id = models.UUIDField(primary_key=True, default=uuid7, editable=False)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='crawl_sessions')
    
    # Crawl Configuration
    domain = models.CharField(max_length=255)
    max_pages = models.IntegerField(default=200)
    max_depth = models.IntegerField(default=2)
    
    # Status Tracking
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending')
    pages_crawled = models.IntegerField(default=0)
    pages_failed = models.IntegerField(default=0)
    
    # Error Handling
    error_message = models.TextField(blank=True, null=True)
    failed_at = models.DateTimeField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    
    # Historical Tracking
    is_recrawl = models.BooleanField(default=False)
    previous_crawl = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='recrawls'
    )

    # AI Classification Status (to be updated by FastAPI microservice)
    classification_status = models.CharField(
        max_length=20,
        default='not_started',
        choices=[
            ('not_started', 'Not Started'),
            ('pending',     'Pending'),
            ('processing',  'Processing'),
            ('completed',   'Completed'),
            ('failed',      'Failed'),
        ]
    )

    # Opportunity Detection Fields
    opportunities = models.JSONField(
        default=list,
        blank=True,
        help_text="List of detected SEO opportunities across all crawled pages"
    )
    executive_summary = models.TextField(
        null=True,
        blank=True,
        help_text="AI-generated executive summary for SEO professionals"
    )
    opportunity_status = models.CharField(
        max_length=20,
        default='not_started',
        choices=[
            ('not_started', 'Not Started'),
            ('pending',     'Pending'),
            ('processing',  'Processing'),
            ('completed',   'Completed'),
            ('failed',      'Failed'),
        ],
        help_text="Tracks opportunity detection progress"
    )

    # Field to store unique token for public sharing of crawl results
    share_token = models.CharField(
        max_length=32, 
        unique=True,
        null=True, 
        blank=True,
        help_text="Unique token for public sharing",
        db_index=True 
    )  

    class Meta:
            ordering = ['-created_at']
            indexes = [
                models.Index(fields=['created_by', 'domain', 'created_at']),
                models.Index(fields=['status', 'created_at']),
            ]
    
    def __str__(self):
        return f"{self.domain} - {self.status} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"
    
    def mark_completed(self):
        """Mark crawl as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.save()
    
    def mark_failed(self, error_msg):
        """Mark crawl as failed with error message"""
        self.status = 'failed'
        self.error_message = error_msg
        self.failed_at = timezone.now()
        self.save()

    def save(self, *args, **kwargs):
        # Auto-generate share token on creation
        if not self.share_token:
            self.share_token = secrets.token_urlsafe(16)
        super().save(*args, **kwargs)


class Page(models.Model):
    """
    Represents a single crawled page.
    Stores metrics and SEO data, NOT the actual content (to save space).
    """
    
    # Identity
    id = models.UUIDField(primary_key=True, default=uuid7, editable=False)
    crawl_session = models.ForeignKey(CrawlSession, on_delete=models.CASCADE, related_name='pages')
    url = models.URLField(max_length=2048)
    
    # Basic Page Info
    title = models.CharField(max_length=500, blank=True)
    title_length = models.IntegerField(default=0)
    status_code = models.IntegerField()
    content_type = models.CharField(max_length=100, blank=True)
    
    # Content Metrics (calculated from extracted text, text not stored)
    word_count = models.IntegerField(default=0)
    sentence_count = models.IntegerField(default=0)
    readability_score = models.FloatField(null=True, blank=True)
    
    # SEO Fields
    meta_description = models.TextField(blank=True)
    meta_description_length = models.IntegerField(default=0)
    canonical_url = models.URLField(max_length=2048, null=True, blank=True)
    
    # Heading Counts (just numbers, not actual text)
    h1_count = models.IntegerField(default=0)
    h2_count = models.IntegerField(default=0)
    
    # Image Analysis
    image_count = models.IntegerField(default=0)
    images_with_alt = models.IntegerField(default=0)
    images_without_alt = models.IntegerField(default=0)
    
    # Performance
    response_time_ms = models.IntegerField(default=0)
    
    # Crawl Metadata
    crawl_depth = models.IntegerField(default=0)
    last_modified = models.DateTimeField(null=True, blank=True)
    crawled_at = models.DateTimeField(auto_now_add=True)
    
    # Duplicate Detection
    is_duplicate_title = models.BooleanField(default=False)
    is_duplicate_description = models.BooleanField(default=False)
    duplicate_of = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='duplicates'
    )

    # AI Classification Fields (written by FastAPI microservice)
    ai_content_type = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        choices=[
            ('blog_post',     'Blog Post'),
            ('product_page',  'Product Page'),
            ('landing_page',  'Landing Page'),
            ('about',         'About Page'),
            ('other',         'Other'),
        ]
    )
    content_depth = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        choices=[
            ('thin',        'Thin'),
            ('moderate',    'Moderate'),
            ('substantial', 'Substantial'),
        ]
    )
    page_intent = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        choices=[
            ('informational',  'Informational'),
            ('transactional',  'Transactional'),
            ('navigational',   'Navigational'),
        ]
    )
    seo_issues       = models.JSONField(default=list, blank=True)
    quality_score    = models.IntegerField(null=True, blank=True)
    quality_band     = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        choices=[
            ('Poor',       'Poor'),
            ('Needs Work', 'Needs Work'),
            ('Good',       'Good'),
            ('Excellent',  'Excellent'),
        ]
    )
    ai_summary            = models.TextField(blank=True, null=True)
    classified_at         = models.DateTimeField(null=True, blank=True)
    classification_model  = models.CharField(max_length=50, blank=True, null=True)
    
    class Meta:
        ordering = ['crawl_depth', '-crawled_at']
        indexes = [
            models.Index(fields=['crawl_session', 'crawl_depth']),
            models.Index(fields=['crawl_session', 'status_code']),
            models.Index(fields=['url']),
        ]
    
    def __str__(self):
        return f"{self.url} ({self.status_code})"


class DomainCrawlLock(models.Model):
    """
    Prevents re-crawling the same domain within 30 minutes.
    Enforces the cooldown period to save resources.
    """
    
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    domain = models.CharField(max_length=255)
    last_successful_crawl = models.ForeignKey(CrawlSession, on_delete=models.CASCADE)
    locked_until = models.DateTimeField()
    
    class Meta:
        unique_together = ('user', 'domain')
        indexes = [
            models.Index(fields=['user', 'domain', 'locked_until']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.domain} (locked until {self.locked_until})"
    
    @property
    def is_locked(self):
        """Check if domain is still locked"""
        return timezone.now() < self.locked_until
    
    @classmethod
    def check_lock(cls, user, domain):
        """
        Check if domain is locked for user.
        Returns (is_locked: bool, lock_obj: DomainCrawlLock or None)
        """
        try:
            lock = cls.objects.get(user=user, domain=domain)
            if lock.is_locked:
                return True, lock
            else:
                # Lock expired, delete it
                lock.delete()
                return False, None
        except cls.DoesNotExist:
            return False, None
    
    @classmethod
    def create_lock(cls, user, domain, crawl_session, cooldown_minutes=30):
        """Create a new domain lock"""
        locked_until = timezone.now() + timedelta(minutes=cooldown_minutes)
        lock, created = cls.objects.update_or_create(
            user=user,
            domain=domain,
            defaults={
                'last_successful_crawl': crawl_session,
                'locked_until': locked_until
            }
        )
        return lock