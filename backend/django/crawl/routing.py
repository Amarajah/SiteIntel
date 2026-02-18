"""
WebSocket URL routing for the crawl app.
"""

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    re_path(
        r'ws/crawls/(?P<crawl_id>[^/]+)/$',
        consumers.CrawlConsumer.as_asgi()
    ),
]