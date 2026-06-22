"""Django settings for Blacksmith — Live AI Agent Playground."""
from pathlib import Path

from dotenv import load_dotenv
import os

BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env (GROQ_API_KEY etc.) if present.
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-blacksmith-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    # NOTE: daphne is intentionally NOT used. It pulls twisted -> zope.interface,
    # which collides with gradio (a fastrtc dependency) on Python 3.14
    # (AttributeError: __provides__). Run the app with uvicorn instead:
    #   uvicorn blacksmith.asgi:application --reload
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "channels",
    # Blacksmith apps
    "agents",
    "playground",
    "rag",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    # CSRF intentionally relaxed for the JSON API in dev (see views: csrf_exempt).
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "blacksmith.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "static"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

ASGI_APPLICATION = "blacksmith.asgi.application"

CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"},
}

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Blacksmith / Groq config ---
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
BLACKSMITH = {
    "CHAT_MODEL": os.environ.get("BLACKSMITH_CHAT_MODEL", "llama-3.3-70b-versatile"),
    "STT_MODEL": os.environ.get("BLACKSMITH_STT_MODEL", "whisper-large-v3-turbo"),
    # TTS is fastrtc's local Kokoro model (no API key/terms) — see voice/stream.py.
    "EMBED_MODEL": os.environ.get("BLACKSMITH_EMBED_MODEL", "BAAI/bge-small-en-v1.5"),
}
