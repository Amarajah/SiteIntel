from django.contrib import admin
from django.utils.html import format_html
from .models import CrawlSession, Page, DomainCrawlLock


@admin.register(CrawlSession)
class CrawlSessionAdmin(admin.ModelAdmin):
    """Admin interface for CrawlSession"""
    
    list_display = [
        'domain',
        'status',
        'pages_crawled',
        'pages_failed',
        'classification_status', 
        'opportunity_status',  
        'created_by',
        'created_at',
        'completed_at'
    ]
    
    list_filter = [
        'status',
        'created_at',
        'is_recrawl'
    ]
    
    search_fields = [
        'domain',
        'created_by__username',
        'created_by__email'
    ]
    
    readonly_fields = [
        'id',
        'created_at',
        'updated_at',
        'completed_at',
        'failed_at'
    ]
    
    fieldsets = (
        ('Basic Info', {
            'fields': ('id', 'created_by', 'domain')
        }),
        ('Configuration', {
            'fields': ('max_pages', 'max_depth')
        }),
        ('Status', {
            'fields': ('status', 'pages_crawled', 'pages_failed')
        }),
        ('Error Info', {
            'fields': ('error_message', 'failed_at'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'completed_at')
        }),
        ('Historical', {
            'fields': ('is_recrawl', 'previous_crawl'),
            'classes': ('collapse',)
        }),
        ('Week 3 — Opportunities', {
            'fields': (
                'opportunity_status',
                'executive_summary',
                'opportunities',
            ),
            'classes': ('collapse',)
        }),
    )


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    """Admin interface for Page with clickable URLs"""
    
    list_display = [
        'clickable_url',
        'title_truncated',
        'status_code',
        'word_count',
        'h1_count',
        'h2_count',
        'image_count',
        'crawl_depth',
        'quality_score',
        'quality_band',
        'ai_content_type',   
        'crawled_at'
    ]
    
    list_filter = [
        'status_code',
        'crawl_depth',
        'is_duplicate_title',
        'is_duplicate_description',
        'crawled_at'
    ]
    
    search_fields = [
        'url',
        'title',
        'meta_description'
    ]
    
    readonly_fields = [
        'id',
        'crawled_at',
        'clickable_url_full'
    ]
    
    fieldsets = (
        ('Identity', {
            'fields': ('id', 'crawl_session', 'clickable_url_full')
        }),
        ('Basic Info', {
            'fields': (
                'title',
                'title_length',
                'status_code',
                'content_type',
                'response_time_ms'
            )
        }),
        ('Content Metrics', {
            'fields': (
                'word_count',
                'sentence_count',
                'readability_score'
            )
        }),
        ('SEO', {
            'fields': (
                'meta_description',
                'meta_description_length',
                'canonical_url',
                'h1_count',
                'h2_count'
            )
        }),
        ('Images', {
            'fields': (
                'image_count',
                'images_with_alt',
                'images_without_alt'
            )
        }),
        ('Crawl Info', {
            'fields': (
                'crawl_depth',
                'last_modified',
                'crawled_at'
            )
        }),
        ('Duplicates', {
            'fields': (
                'is_duplicate_title',
                'is_duplicate_description',
                'duplicate_of'
            ),
            'classes': ('collapse',)
        }),
        # AI fieldsets
        ('AI Classification', {
            'fields': (
                'ai_content_type',
                'content_depth',
                'page_intent',
                'seo_issues',
                'quality_score',
                'quality_band',
                'ai_summary',
                'classified_at',
                'classification_model',
            ),
            'classes': ('collapse',)   # collapsed by default, click to expand
        }),
    )
    
    def clickable_url(self, obj):
        """Shortened clickable URL for list view"""
        url_display = obj.url[:60] + '...' if len(obj.url) > 60 else obj.url
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            obj.url,
            url_display
        )
    clickable_url.short_description = 'URL'
    
    def clickable_url_full(self, obj):
        """Full clickable URL for detail view"""
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
            obj.url,
            obj.url
        )
    clickable_url_full.short_description = 'Page URL'
    
    def title_truncated(self, obj):
        """Truncated title for list view"""
        if not obj.title:
            return '(No title)'
        return obj.title[:50] + '...' if len(obj.title) > 50 else obj.title
    title_truncated.short_description = 'Title'


@admin.register(DomainCrawlLock)
class DomainCrawlLockAdmin(admin.ModelAdmin):
    """Admin interface for DomainCrawlLock"""
    
    list_display = [
        'user',
        'domain',
        'locked_until',
        'is_currently_locked'
    ]
    
    list_filter = [
        'locked_until'
    ]
    
    search_fields = [
        'domain',
        'user__username',
        'user__email'
    ]
    
    def is_currently_locked(self, obj):
        """Show if lock is still active"""
        return obj.is_locked
    is_currently_locked.boolean = True
    is_currently_locked.short_description = 'Currently Locked'