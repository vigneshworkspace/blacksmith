"""URL configuration for Blacksmith.

Serves the (fixed) static frontend and mounts the agents REST API.
Frontend HTML is served raw via FileResponse to avoid Django template
escaping of the Tailwind/JS braces in the mockup.
"""
from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path
from django.views.static import serve as static_serve


def _serve(filename):
    def view(_request):
        fpath = settings.BASE_DIR / "static" / filename
        if not fpath.exists():
            raise Http404(filename)
        resp = FileResponse(open(fpath, "rb"), content_type="text/html")
        resp["Cache-Control"] = "no-store"
        return resp

    return view


def _static_nocache(request, path):
    # Serve static assets with no-store so edits show up without a hard refresh (dev).
    resp = static_serve(request, path, document_root=settings.BASE_DIR / "static")
    resp["Cache-Control"] = "no-store"
    return resp


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("agents.urls")),
    # Serve static assets directly (works under uvicorn, not just runserver).
    path("static/<path:path>", _static_nocache),
    path("", _serve("index.html")),          # the playground app
    path("landing", _serve("main.html")),    # marketing landing page
]
