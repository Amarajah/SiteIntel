"""
URL routing for crawl API.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = 'crawl'

# Router for ViewSet
router = DefaultRouter()
router.register(r'', views.CrawlSessionViewSet, basename='crawlsession')

urlpatterns = [
    path('', include(router.urls)),
    path('share/<str:share_token>/', views.public_crawl_view, name='public-crawl'), 
    path('share/<str:share_token>/export-pdf/', views.public_crawl_pdf, name='public-crawl-pdf'),
]