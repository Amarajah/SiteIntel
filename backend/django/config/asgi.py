"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/asgi/
"""

"""
ASGI config for SiteIntel.
Handles both HTTP requests and WebSocket connections.
"""


import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from crawl.routing import websocket_urlpatterns

application = ProtocolTypeRouter({
    "http":      get_asgi_application(),
    "websocket": URLRouter(websocket_urlpatterns),
})