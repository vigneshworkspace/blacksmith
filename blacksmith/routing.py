"""Channels WebSocket routes."""
from django.urls import re_path

from playground.consumers import PlaygroundConsumer

websocket_urlpatterns = [
    re_path(r"^ws/playground/(?P<session_key>[\w.-]+)/$", PlaygroundConsumer.as_asgi()),
]
