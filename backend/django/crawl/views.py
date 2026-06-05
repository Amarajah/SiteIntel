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

from rest_framework.permissions import AllowAny
from rest_framework import status as http_status

from .models import CrawlSession, Page, DomainCrawlLock
from .serializers import (
    CrawlSessionSerializer,
    CrawlSessionCreateSerializer,
    CrawlSessionDetailSerializer,
    PageSerializer,
    DomainCrawlLockSerializer,
    PageInsightSerializer,
)
from .tasks import crawl_website_task, classify_pages_task, detect_opportunities_task
from django.http import HttpResponse
import logging
from .services.pdf_generator import PDFReportGenerator

logger = logging.getLogger(__name__)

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
            "max_pages": 200,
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
            max_pages=serializer.validated_data.get('max_pages', 200),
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
        Get all pages for a crawl session (no pagination for frontend display).
        
        GET /api/crawls/{id}/pages/
        Query params:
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
            try:
                pages = pages.filter(word_count__gte=int(min_words))
            except ValueError:
                return Response(
                    {'error': 'min_words must be an integer'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        max_words = request.query_params.get('max_words')
        if max_words:
            try:
                        pages = pages.filter(word_count__lte=int(max_words))
            except ValueError:
                return Response(
                    {'error': 'max_words must be an integer'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        # Order by crawl depth, then by crawled_at
        pages = pages.order_by('crawl_depth', '-crawled_at')
        
        # Added pagination for better performance with large crawls, but keep page size large for frontend display
        paginator = StandardResultsSetPagination()
        paginated_pages = paginator.paginate_queryset(pages, request)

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
    
    @action(detail=True, methods=['get'])
    def insights(self, request, pk=None):
        """
        GET /api/crawls/{id}/insights/

        Returns everything the frontend needs in one call:
        - classification_status
        - classified_pages 
        - opportunity_status
        - opportunities
        - executive_summary

        Never returns empty — always returns a status so the
        frontend knows exactly what to show.
        """

        crawl_session = self.get_object()

        # Build classified pages section
        if crawl_session.classification_status == 'completed':
            classified_pages = Page.objects.filter(
                crawl_session=crawl_session,
                classified_at__isnull=False
            ).order_by('quality_score')
            pages_data = PageInsightSerializer(classified_pages, many=True).data
        else:
            pages_data = []

        # Build opportunities section 
        if crawl_session.opportunity_status == 'completed':
            opportunities    = crawl_session.opportunities or []
            executive_summary = crawl_session.executive_summary or ""
        else:
            opportunities    = []
            executive_summary = ""

        # Build classification status message
        if crawl_session.classification_status == 'completed':
            classification_message = None
        elif crawl_session.classification_status in ['pending', 'processing']:
            classification_message = 'AI page analysis in progress.'
        elif crawl_session.classification_status == 'failed':
            classification_message = 'AI page analysis encountered an error.'
        else:
            classification_message = 'AI page analysis has not started yet.'

        # Build opportunity status message
        if crawl_session.opportunity_status == 'completed':
            opportunity_message = None
        elif crawl_session.opportunity_status in ['pending', 'processing']:
            opportunity_message = 'Opportunity detection in progress.'
        elif crawl_session.opportunity_status == 'failed':
            opportunity_message = 'Opportunity detection encountered an error.'
        else:
            opportunity_message = 'Opportunity detection has not started yet.'

        return Response({
            # Always return a status so frontend knows what to show
            # Classification results
            'classification_status':  crawl_session.classification_status,
            'classification_message': classification_message,
            'classified_pages':       pages_data,
            'total_classified':       len(pages_data),
            'retry_available':        crawl_session.classification_status == 'failed',
            # Opportunity detection results
            'opportunity_status':     crawl_session.opportunity_status,
            'opportunity_message':    opportunity_message,
            'opportunities':          opportunities,
            'total_opportunities':    len(opportunities),
            'executive_summary':      executive_summary,
            'retry_opportunities_available': crawl_session.opportunity_status == 'failed',
        })
    
    @action(detail=True, methods=['get'], url_path='export-pdf')
    def export_pdf(self, request, pk=None):
        """
        Export crawl results as PDF report.
        
        GET /api/crawls/{id}/export-pdf/
        
        Returns: PDF file download
        """
        crawl_session = self.get_object()
        
        # Check if crawl is complete
        if crawl_session.status != 'completed':
            return Response(
                {'error': 'Crawl not complete', 'message': 'Please wait for the crawl to finish before exporting.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check if classification is complete
        if crawl_session.classification_status != 'completed':
            return Response(
                {'error': 'Analysis not complete', 'message': 'Please wait for AI analysis to finish before exporting.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Get crawl data
            crawl_data = CrawlSessionDetailSerializer(crawl_session).data
            
            # Get insights data (reuse insights logic)
            if crawl_session.classification_status == 'completed':
                classified_pages = Page.objects.filter(
                    crawl_session=crawl_session,
                    classified_at__isnull=False
                ).order_by('-quality_score')
                pages_data = PageInsightSerializer(classified_pages, many=True).data
            else:
                pages_data = []
            
            if crawl_session.opportunity_status == 'completed':
                opportunities = crawl_session.opportunities or []
                executive_summary = crawl_session.executive_summary or ""
            else:
                opportunities = []
                executive_summary = ""
            
            insights_data = {
                'classification_status': crawl_session.classification_status,
                'classified_pages': pages_data,
                'opportunity_status': crawl_session.opportunity_status,
                'opportunities': opportunities,
                'executive_summary': executive_summary,
            }
            
            # Get all pages
            pages = Page.objects.filter(crawl_session=crawl_session)
            pages_serializer = PageSerializer(pages, many=True)
            
            # Generate PDF
            generator = PDFReportGenerator(crawl_data, insights_data, pages_serializer.data)
            pdf_buffer = generator.generate()
            
            # Create response
            response = HttpResponse(pdf_buffer, content_type='application/pdf')
            filename = f"siteintel-report-{crawl_session.domain}-{crawl_session.created_at.strftime('%Y%m%d')}.pdf"
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            
            return response
            
        except Exception as e:
            logger.error(f"PDF generation failed for crawl {pk}: {e}")
            return Response(
                {'error': 'PDF generation failed', 'message': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['post'])
    def retry_classification(self, request, pk=None):
        """
        POST /api/crawls/{id}/retry_classification/
        Re-queues the classification Celery task for a failed classification.

        Key point: This is COMPLETELY separate from recrawl.
        - No new spider run
        - No domain lock check
        - No new HTTP requests to the target website
        - Just re-reads existing Page rows → calls FastAPI → writes results back

        Only works when classification_status = 'failed'
        """

        crawl_session = self.get_object()

        # Guard: only allow retry if classification actually failed
        if crawl_session.classification_status != 'failed':
            return Response(
                {
                    'error':   'Cannot retry',
                    'message': f'Classification status is "{crawl_session.classification_status}". '
                               f'Retry is only available when status is "failed".',
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Guard: can only classify completed crawls
        if crawl_session.status != 'completed':
            return Response(
                {
                    'error':   'Crawl not completed',
                    'message': 'Classification can only run on completed crawl sessions.',
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # Reset status so insights endpoint shows "processing" while retrying
        crawl_session.classification_status = 'pending'
        crawl_session.save()

        # Re-queue the Celery task
        
        classify_pages_task.delay(str(crawl_session.id))

        return Response({
            'message':               'Classification retry queued.',
            'classification_status': 'pending',
            'crawl_id':              str(crawl_session.id),
        })
    
    @action(detail=True, methods=['post'])
    def retry_opportunities(self, request, pk=None):
        """
        POST /api/crawls/{id}/retry_opportunities/

        Re-queues detect_opportunities_task when opportunity_status = 'failed'.
        Completely separate from retry_classification — only touches
        opportunity fields, never re-runs the spider or classification.
        """

        crawl_session = self.get_object()

        if crawl_session.opportunity_status != 'failed':
            return Response(
                {
                    'error':   'Cannot retry',
                    'message': f'Opportunity status is "{crawl_session.opportunity_status}". '
                            f'Retry is only available when status is "failed".',
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        if crawl_session.classification_status != 'completed':
            return Response(
                {
                    'error':   'Classification not complete',
                    'message': 'Opportunities can only be detected after '
                            'page classification has completed.',
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        crawl_session.opportunity_status = 'pending'
        crawl_session.save()

        # Will uncomment when detect_opportunities_task exists
       
        detect_opportunities_task.delay(str(crawl_session.id))

        return Response({
            'message':              'Opportunity detection retry queued.',
            'opportunity_status':   'pending',
            'crawl_id':             str(crawl_session.id),
        })
    
@api_view(['GET'])
@permission_classes([AllowAny])
def public_crawl_view(request, share_token):
    """
    Public endpoint for shared crawl results.
    GET /api/share/{token}/
    Returns full crawl data including insights and pages.
    """
    try:
        crawl = CrawlSession.objects.get(share_token=share_token)
    except CrawlSession.DoesNotExist:
        return Response(
            {'error': 'Shared crawl not found'},
            status=http_status.HTTP_404_NOT_FOUND
        )
    
    # Get full crawl details
    detail_serializer = CrawlSessionDetailSerializer(crawl)
    
    # Get insights
    insights_data = build_insights_response(crawl)
    
    # Get all pages
    pages = Page.objects.filter(crawl_session=crawl)
    pages_serializer = PageSerializer(pages, many=True)
    
    return Response({
        'crawl': detail_serializer.data,
        'insights': insights_data,
        'pages': pages_serializer.data,
    })


def build_insights_response(crawl):
    """Helper to build insights data (reused from insights action)"""
    if crawl.classification_status == 'completed':
        classified_pages = Page.objects.filter(
            crawl_session=crawl,
            classified_at__isnull=False
        ).order_by('quality_score')
        pages_data = PageInsightSerializer(classified_pages, many=True).data
    else:
        pages_data = []
    
    if crawl.opportunity_status == 'completed':
        opportunities = crawl.opportunities or []
        executive_summary = crawl.executive_summary or ""
    else:
        opportunities = []
        executive_summary = ""
    
    return {
        'classification_status': crawl.classification_status,
        'classified_pages': pages_data,
        'total_classified': len(pages_data),
        'opportunity_status': crawl.opportunity_status,
        'opportunities': opportunities,
        'total_opportunities': len(opportunities),
        'executive_summary': executive_summary,
    }

@api_view(['GET'])
@permission_classes([AllowAny])
def public_crawl_pdf(request, share_token):
    """
    Export shared crawl results as PDF (no auth required).
    
    GET /api/share/{token}/export-pdf/
    
    Returns: PDF file download
    """
    try:
        crawl = CrawlSession.objects.get(share_token=share_token)
    except CrawlSession.DoesNotExist:
        return Response(
            {'error': 'Shared crawl not found'},
            status=http_status.HTTP_404_NOT_FOUND
        )
    
    # Check if crawl is complete
    if crawl.status != 'completed' or crawl.classification_status != 'completed':
        return Response(
            {'error': 'Analysis not complete'},
            status=http_status.HTTP_400_BAD_REQUEST
        )
    
    try:
        # Get crawl data
        from .serializers import CrawlSessionDetailSerializer, PageSerializer, PageInsightSerializer
        crawl_data = CrawlSessionDetailSerializer(crawl).data
        
        # Get insights
        classified_pages = Page.objects.filter(
            crawl_session=crawl,
            classified_at__isnull=False
        ).order_by('-quality_score')
        pages_data = PageInsightSerializer(classified_pages, many=True).data
        
        opportunities = crawl.opportunities or []
        executive_summary = crawl.executive_summary or ""
        
        insights_data = {
            'classified_pages': pages_data,
            'opportunities': opportunities,
            'executive_summary': executive_summary,
        }
        
        # Get all pages
        pages = Page.objects.filter(crawl_session=crawl)
        pages_serializer = PageSerializer(pages, many=True)
        
        # Generate PDF
        generator = PDFReportGenerator(crawl_data, insights_data, pages_serializer.data)
        pdf_buffer = generator.generate()
        
        # Create response
        response = HttpResponse(pdf_buffer, content_type='application/pdf')
        filename = f"siteintel-report-{crawl.domain}-{crawl.created_at.strftime('%Y%m%d')}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        return response
        
    except Exception as e:
        return Response(
            {'error': 'PDF generation failed', 'message': str(e)},
            status=http_status.HTTP_500_INTERNAL_SERVER_ERROR
        )