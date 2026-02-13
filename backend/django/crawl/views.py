"""
REST API views for crawl endpoints.
"""

from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.utils import timezone
from django.db.models import Sum

from .models import CrawlSession, Page, DomainCrawlLock
from .serializers import (
    CrawlSessionSerializer,
    CrawlSessionCreateSerializer,
    CrawlSessionDetailSerializer,
    PageSerializer,
    DomainCrawlLockSerializer,
)
from .tasks import crawl_website_task


class StandardResultsSetPagination(PageNumberPagination):
    """Standard pagination - 20 items per page"""
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class CrawlSessionViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing crawl sessions.
    
    list: Get all user's crawls
    retrieve: Get single crawl details
    create: Start new crawl
    destroy: Delete crawl
    """
    
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    
    def get_queryset(self):
        """Only return crawls created by current user"""
        return CrawlSession.objects.filter(
            created_by=self.request.user
        ).order_by('-created_at')
    
    def get_serializer_class(self):
        """Use different serializers for different actions"""
        if self.action == 'create':
            return CrawlSessionCreateSerializer
        elif self.action == 'retrieve':
            return CrawlSessionDetailSerializer
        return CrawlSessionSerializer
    
    def create(self, request):
        """
        Create new crawl session and start crawling.
        
        POST /api/crawls/
        Body: {
            "domain": "example.com",
            "max_pages": 50,
            "max_depth": 2
        }
        """
        
        serializer = CrawlSessionCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )
        
        domain = serializer.validated_data['domain']
        
        # Check rate limiting (10 crawls per hour)
        one_hour_ago = timezone.now() - timezone.timedelta(hours=1)
        recent_crawls = CrawlSession.objects.filter(
            created_by=request.user,
            created_at__gte=one_hour_ago
        ).count()
        
        if recent_crawls >= 10:
            return Response(
                {
                    'error': 'Rate limit exceeded',
                    'message': 'You can only create 10 crawls per hour',
                    'limit': 10,
                    'current': recent_crawls
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        # Check domain lock (30-minute cooldown)
        is_locked, lock = DomainCrawlLock.check_lock(request.user, domain)
        
        if is_locked:
            return Response(
                {
                    'error': 'Domain locked',
                    'message': f'Domain was recently crawled. Please wait {lock.locked_until - timezone.now()}',
                    'locked_until': lock.locked_until,
                    'existing_crawl_id': str(lock.last_successful_crawl.id),
                    'lock_info': DomainCrawlLockSerializer(lock).data
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        # Check for previous crawl (for historical tracking)
        previous_crawl = CrawlSession.objects.filter(
            created_by=request.user,
            domain=domain,
            status='completed'
        ).order_by('-created_at').first()
        
        # Create crawl session
        crawl_session = CrawlSession.objects.create(
            domain=domain,
            max_pages=serializer.validated_data.get('max_pages', 50),
            max_depth=serializer.validated_data.get('max_depth', 2),
            created_by=request.user,
            status='pending',
            is_recrawl=previous_crawl is not None,
            previous_crawl=previous_crawl
        )
        
        # Trigger async crawl task
        task = crawl_website_task.delay(str(crawl_session.id))
        
        # Return response
        response_data = CrawlSessionSerializer(crawl_session).data
        response_data['task_id'] = task.id
        response_data['message'] = 'Crawl started successfully'
        
        return Response(
            response_data,
            status=status.HTTP_201_CREATED
        )
    
    @action(detail=True, methods=['get'])
    def pages(self, request, pk=None):
        """
        Get all pages for a crawl session.
        
        GET /api/crawls/{id}/pages/
        Query params:
            - page: Page number
            - page_size: Items per page (max 100)
            - status_code: Filter by status code
            - min_words: Minimum word count
            - max_words: Maximum word count
        """
        
        crawl_session = self.get_object()
        
        # Get pages
        pages = Page.objects.filter(crawl_session=crawl_session)
        
        # Apply filters
        status_code = request.query_params.get('status_code')
        if status_code:
            pages = pages.filter(status_code=status_code)
        
        min_words = request.query_params.get('min_words')
        if min_words:
            pages = pages.filter(word_count__gte=int(min_words))
        
        max_words = request.query_params.get('max_words')
        if max_words:
            pages = pages.filter(word_count__lte=int(max_words))
        
        # Order by crawl depth, then by crawled_at
        pages = pages.order_by('crawl_depth', '-crawled_at')
        
        # Paginate
        paginator = self.pagination_class()
        paginated_pages = paginator.paginate_queryset(pages, request)
        
        # Serialize
        serializer = PageSerializer(paginated_pages, many=True)
        
        return paginator.get_paginated_response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def domain_history(self, request):
        """
        Get crawl history for a specific domain.
        
        GET /api/crawls/domain_history/?domain=example.com
        """
        
        domain = request.query_params.get('domain')
        
        if not domain:
            return Response(
                {'error': 'domain parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Clean domain
        domain = domain.replace('https://', '').replace('http://', '').rstrip('/')
        
        # Get all crawls for this domain by current user
        crawls = CrawlSession.objects.filter(
            created_by=request.user,
            domain=domain
        ).order_by('-created_at')
        
        serializer = CrawlSessionSerializer(crawls, many=True)
        
        return Response({
            'domain': domain,
            'crawl_count': crawls.count(),
            'crawls': serializer.data
        })
    
    @action(detail=True, methods=['post'])
    def recrawl(self, request, pk=None):
        """
        Force re-crawl of a domain (after 30-minute cooldown).
        
        POST /api/crawls/{id}/recrawl/
        """
        
        original_crawl = self.get_object()
        domain = original_crawl.domain
        
        # Check domain lock
        is_locked, lock = DomainCrawlLock.check_lock(request.user, domain)
        
        if is_locked:
            return Response(
                {
                    'error': 'Domain still locked',
                    'message': f'Please wait {lock.locked_until - timezone.now()}',
                    'locked_until': lock.locked_until
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        # Create new crawl
        new_crawl = CrawlSession.objects.create(
            domain=domain,
            max_pages=original_crawl.max_pages,
            max_depth=original_crawl.max_depth,
            created_by=request.user,
            status='pending',
            is_recrawl=True,
            previous_crawl=original_crawl
        )
        
        # Start crawl
        task = crawl_website_task.delay(str(new_crawl.id))
        
        response_data = CrawlSessionSerializer(new_crawl).data
        response_data['task_id'] = task.id
        response_data['message'] = 'Re-crawl started successfully'
        
        return Response(response_data, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """GET /api/crawls/stats/"""
        
        crawls = CrawlSession.objects.filter(created_by=request.user)

        total_crawls       = crawls.count()
        completed_crawls   = crawls.filter(status='completed').count()
        failed_crawls      = crawls.filter(status='failed').count()
        pending_crawls     = crawls.filter(status__in=['pending', 'crawling']).count()
        total_pages        = crawls.aggregate(t=Sum('pages_crawled'))['t'] or 0
        total_pages_failed = crawls.aggregate(t=Sum('pages_failed'))['t'] or 0
        domains            = list(crawls.values_list('domain', flat=True).distinct())
        recent_crawls      = crawls.order_by('-created_at')[:5]

        return Response({
            'total_crawls':        total_crawls,
            'completed_crawls':    completed_crawls,
            'failed_crawls':       failed_crawls,
            'pending_crawls':      pending_crawls,
            'total_pages_crawled': total_pages,
            'total_pages_failed':  total_pages_failed,
            'unique_domains':      len(domains),
            'domains_crawled':     domains,
            'recent_crawls':       CrawlSessionSerializer(recent_crawls, many=True).data
        })
    
    @action(detail=False, methods=['get'])
    def domain_lock(self, request):
        """
        GET /api/crawls/domain_lock/?domain=example.com
        Check if a domain is currently locked.
        """
        domain = request.query_params.get('domain')

        if not domain:
            return Response(
                {'error': 'domain parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        domain = domain.replace('https://', '').replace('http://', '').rstrip('/')

        is_locked, lock = DomainCrawlLock.check_lock(request.user, domain)

        if is_locked:
            return Response({
                'is_locked': True,
                'lock':      DomainCrawlLockSerializer(lock).data
            })

        return Response({
            'is_locked': False,
            'message':   'Domain is available for crawling'
        })