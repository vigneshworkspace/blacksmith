"""ASGI entrypoint for Blacksmith.

Phase 1: Django (HTTP) + Channels (WebSocket).
Phase 4: the `http` branch is wrapped to delegate `/voice/*` to a mounted
FastAPI app hosting the fastrtc voice stream; everything else stays on Django.
"""
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "blacksmith.settings")

from django.core.asgi import get_asgi_application

django_asgi_app = get_asgi_application()

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter

from blacksmith.routing import websocket_urlpatterns

# Mount the fastrtc voice app (FastAPI) under /voice; everything else -> Django.
# If voice deps are missing, voice_app is None and the app still boots.
try:
    from voice.stream import voice_app
except Exception:  # noqa: BLE001
    voice_app = None


async def http_app(scope, receive, send):
    if voice_app is not None and scope.get("path", "").startswith("/voice"):
        await voice_app(scope, receive, send)
    else:
        await django_asgi_app(scope, receive, send)


application = ProtocolTypeRouter(
    {
        "http": http_app,
        "websocket": AuthMiddlewareStack(URLRouter(websocket_urlpatterns)),
    }
)
