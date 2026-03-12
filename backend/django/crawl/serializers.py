"""
Serializers for crawl API endpoints.
Converts model instances to/from JSON.
"""

from rest_framework import serializers
from .models import CrawlSession, Page, DomainCrawlLock


class PageSerializer(serializers.ModelSerializer):
    """
    Serializer for Page model.
    Returns all page data for API responses.
    """
    
    class Meta:
        model = Page
        fields = [
            'id',
            'url',
            'title',
            'title_length',
            'status_code',
            'content_type',
            'word_count',
            'sentence_count',
            'readability_score',
            'meta_description',
            'meta_description_length',
            'canonical_url',
            'h1_count',
            'h2_count',
            'image_count',
            'images_with_alt',
            'images_without_alt',
            'response_time_ms',
            'crawl_depth',
            'last_modified',
            'crawled_at',
            'is_duplicate_title',
            'is_duplicate_description',
            'duplicate_of'
        ]
        read_only_fields = ['id', 'crawled_at']


class PageListSerializer(serializers.ModelSerializer):
    """
    Simplified serializer for page lists.
    Returns only essential fields for better performance.
    """
    
    class Meta:
        model = Page
        fields = [
            'id',
            'url',
            'title',
            'status_code',
            'word_count',
            'h1_count',
            'h2_count',
            'crawl_depth',
            'crawled_at'
        ]


class CrawlSessionSerializer(serializers.ModelSerializer):
    """
    Serializer for CrawlSession model.
    Includes user info and basic stats.
    """
    
    created_by_username = serializers.CharField(
        source='created_by.username',
        read_only=True
    )
    
    created_by_email = serializers.CharField(
        source='created_by.email',
        read_only=True
    )
    
    class Meta:
        model = CrawlSession
        fields = [
            'id',
            'domain',
            'max_pages',
            'max_depth',
            'status',
            'pages_crawled',
            'pages_failed',
            'error_message',
            'failed_at',
            'created_at',
            'updated_at',
            'completed_at',
            'is_recrawl',
            'previous_crawl',
            'created_by',
            'created_by_username',
            'created_by_email',
            'classification_status',
            'opportunity_status',   
            'share_token',
        ]
        read_only_fields = [
            'id',
            'status',
            'pages_crawled',
            'pages_failed',
            'error_message',
            'failed_at',
            'created_at',
            'updated_at',
            'completed_at',
            'created_by',
            'classification_status',
            'opportunity_status',
        ]


class CrawlSessionCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating new crawls.
    Validates domain and limits.
    """
    
    class Meta:
        model = CrawlSession
        fields = ['domain', 'max_pages', 'max_depth']
    
    def validate_domain(self, value):
        """Validate domain format"""
        # Remove protocol if included
        value = value.replace('https://', '').replace('http://', '')
        # Remove trailing slash
        value = value.rstrip('/')
        # Remove www. if present
        value = value.replace('www.', '')
        
        # Basic validation
        if not value or '/' in value:
            raise serializers.ValidationError(
                "Invalid domain. Use format: example.com"
            )
        
        return value
    
    def validate_max_pages(self, value):
        """Validate max_pages is within limits"""
        if value < 1:
            raise serializers.ValidationError("max_pages must be at least 1")
        if value > 200:
            raise serializers.ValidationError("max_pages cannot exceed 200")
        return value
    
    def validate_max_depth(self, value):
        """Validate max_depth is within limits"""
        if value < 0:
            raise serializers.ValidationError("max_depth cannot be negative")
        if value > 2:
            raise serializers.ValidationError("max_depth cannot exceed 2")
        return value


class CrawlSessionDetailSerializer(CrawlSessionSerializer):
    """
    Detailed serializer with page count and sample pages.
    Used for individual crawl views.
    """
    
    total_pages = serializers.SerializerMethodField()
    sample_pages = serializers.SerializerMethodField()
    
    class Meta(CrawlSessionSerializer.Meta):
        fields = CrawlSessionSerializer.Meta.fields + [
            'total_pages',
            'sample_pages'
        ]
    
    def get_total_pages(self, obj):
        """Get total page count"""
        return obj.pages.count()
    
    def get_sample_pages(self, obj):
        """Get first 5 pages as sample"""
        pages = obj.pages.all()[:5]
        return PageListSerializer(pages, many=True).data


class DomainCrawlLockSerializer(serializers.ModelSerializer):
    """
    Serializer for domain locks.
    Shows when domain can be re-crawled.
    """
    
    domain = serializers.CharField(read_only=True)
    is_locked = serializers.BooleanField(read_only=True)
    minutes_remaining = serializers.SerializerMethodField()
    
    class Meta:
        model = DomainCrawlLock
        fields = [
            'domain',
            'locked_until',
            'is_locked',
            'minutes_remaining',
            'last_successful_crawl'
        ]
    
    def get_minutes_remaining(self, obj):
        """Calculate minutes until lock expires"""
        if not obj.is_locked:
            return 0
        
        from django.utils import timezone
        diff = obj.locked_until - timezone.now()
        return max(0, int(diff.total_seconds() / 60))


class CrawlStatsSerializer(serializers.Serializer):
    """
    Serializer for user crawl statistics.
    """
    
    total_crawls = serializers.IntegerField()
    completed_crawls = serializers.IntegerField()
    failed_crawls = serializers.IntegerField()
    total_pages_crawled = serializers.IntegerField()
    domains_crawled = serializers.ListField(child=serializers.CharField())
    recent_crawls = CrawlSessionSerializer(many=True)


class PageInsightSerializer(serializers.ModelSerializer):
    """
    Serializer for AI-classified pages.
    Returns only the fields relevant to insights not all 24 page fields.
    Used by GET /api/crawls/{id}/insights/
    """
    
    seo_issues_list = serializers.SerializerMethodField()
    
    class Meta:
        model = Page
        fields = [
            # Identity page so frontend can link to the page
            'id',
            'url',
            'title',
            'word_count',
            'crawl_depth',
            
            # AI classification results
            'ai_content_type',
            'content_depth',
            'page_intent',
            'seo_issues',
            'seo_issues_list',
            'quality_score',
            'quality_band',
            'ai_summary',
            'classified_at',
            'classification_model',
        ]
        read_only_fields = fields
    
    def get_seo_issues_list(self, obj):
        """
        Convert raw seo_issues JSON list to human-readable labels.
        e.g. ["missing_meta", "low_word_count"] →
             ["Missing meta description", "Low word count"]
        """
        ISSUE_LABELS = {
            'missing_meta':      'Missing meta description',
            'duplicate_title':   'Duplicate title',
            'duplicate_meta':    'Duplicate meta description',
            'low_word_count':    'Low word count (under 300 words)',
            'missing_h1':        'Missing H1 tag',
            'multiple_h1':       'Multiple H1 tags',
            'missing_alt_text':  'Images missing alt text',
            'slow_response':     'Slow page response time',
            'thin_content':      'Thin content',
        }
        issues = obj.seo_issues or []
        return [ISSUE_LABELS.get(issue, issue) for issue in issues]