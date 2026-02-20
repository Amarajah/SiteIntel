"""
WebSocket consumer for real-time crawl updates.

Handles one WebSocket connection per crawl session.
Auth flow (send token as first message):
  1. Client connects
  2. Client sends {"type": "auth", "token": "eyJ..."}
  3. Server validates JWT
  4. If valid: join crawl group, start receiving events
  5. If invalid: close connection immediately

Events pushed to client:
  auth_success, crawl_started, crawl_completed,
  classification_started, classification_completed,
  opportunities_started, opportunities_completed,
  all_complete, error
"""

import json
import logging
import asyncio

from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from .models import CrawlSession

logger = logging.getLogger(__name__)

# How long to keep connection open after all_complete event
GRACE_PERIOD_SECONDS = 30


class CrawlConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for a specific crawl session.
    URL: ws://host/ws/crawls/{crawl_id}/
    """

    async def connect(self):
        """
        Client opens WebSocket connection.
        Accept immediately — auth happens on first message.
        """
        self.crawl_id   = self.scope['url_route']['kwargs']['crawl_id']
        self.group_name = f"crawl_{self.crawl_id}"
        self.authenticated = False

        # Accept connection — not authenticated yet
        await self.accept()
        logger.info(
            f"WebSocket connected for crawl {self.crawl_id} "
            f"— awaiting auth"
        )

    async def disconnect(self, close_code):
        """Client disconnected — leave the channel group."""
        if self.authenticated:
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )
        logger.info(
            f"WebSocket disconnected for crawl {self.crawl_id} "
            f"(code={close_code})"
        )

    async def receive(self, text_data):
        """
        Receive message from client.
        Only expected message is the auth token — everything
        else is pushed server → client, never client → server.
        """
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send_event("error", {"message": "Invalid JSON"})
            await self.close()
            return

        msg_type = data.get("type")

        if msg_type == "auth":
            await self.handle_auth(data.get("token"))
        else:
            # We don't accept any other client messages
            await self.send_event(
                "error",
                {"message": f"Unknown message type: {msg_type}"}
            )

    async def handle_auth(self, token: str):
        """
        Validate JWT token sent by client.
        On success: join channel group, send auth_success.
        On failure: send auth_failed, close connection.
        """
        if not token:
            await self.send_event("auth_failed", {"message": "No token provided"})
            await self.close()
            return

        user = await self.validate_token(token)

        if not user:
            await self.send_event("auth_failed", {"message": "Invalid token"})
            await self.close()
            return
        
        if not await self.user_has_access(user, self.crawl_id):
            await self.send_event("auth_failed", {"message": "Access denied to this crawl session"})
            await self.close()
            return

        # Auth passed — join the crawl's channel group
        self.authenticated = True
        self.user = user

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.send_event("test", {"message": "You are now in the group"})
        
        await self.send_event("auth_success", {
            "message":  "Authenticated successfully",
            "crawl_id": self.crawl_id,
            "user":     user.username,
        })

        logger.info(
            f"WebSocket authenticated: user={user.username} "
            f"crawl={self.crawl_id}"
        )

    @database_sync_to_async
    def validate_token(self, token: str):
        """
        Validate JWT token synchronously (DB call).
        Returns User object if valid, None if invalid.
        database_sync_to_async wraps DB call for async context.
        """
        try:
            validated = AccessToken(token)
            user_id = validated['user_id']
            return User.objects.get(id=user_id)
        except (InvalidToken, TokenError, User.DoesNotExist) as e:
            logger.warning(f"WebSocket auth failed: {e}")
            return None
        
    @database_sync_to_async
    def user_has_access(self, user, crawl_id):
        return CrawlSession.objects.filter(
            id=crawl_id,
            created_by=user
        ).exists()

    async def send_event(self, event_type: str, data: dict = None):
        """Send a JSON event to this specific client."""
        await self.send(text_data=json.dumps({
            "type": event_type,
            "data": data or {},
        }))

    # ── Channel layer event handlers ──────────────────────────────
    # These methods are called when Celery publishes to the group.
    # Method name must match the "type" field in group_send().

    async def crawl_started(self, event):
        await self.send_event("crawl_started", event.get("data", {}))

    async def crawl_completed(self, event):
        await self.send_event("crawl_completed", event.get("data", {}))

    async def classification_started(self, event):
        await self.send_event("classification_started", event.get("data", {}))

    async def classification_completed(self, event):
        await self.send_event("classification_completed", event.get("data", {}))

    async def opportunities_started(self, event):
        await self.send_event("opportunities_started", event.get("data", {}))

    async def opportunities_completed(self, event):
        await self.send_event("opportunities_completed", event.get("data", {}))

    async def all_complete(self, event):
        """
        Final event — everything is done.
        Send the event, then close after 30s grace period
        so the client has time to process it.
        """
        await self.send_event("all_complete", event.get("data", {}))
        logger.info(
            f"All complete for crawl {self.crawl_id} — "
            f"closing in {GRACE_PERIOD_SECONDS}s"
        )
        await asyncio.sleep(GRACE_PERIOD_SECONDS)
        await self.close()

    async def ws_error(self, event):
        await self.send_event("error", event.get("data", {}))