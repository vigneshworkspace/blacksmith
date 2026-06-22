"""RAG document endpoints. Full ingest lands in Phase 2."""
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from agents.models import Agent


@csrf_exempt
@require_http_methods(["GET", "POST"])
def documents(request, agent_id):
    agent = get_object_or_404(Agent, pk=agent_id)
    if request.method == "GET":
        return JsonResponse(
            [{"id": d.id, "filename": d.filename} for d in agent.documents.all()],
            safe=False,
        )
    # POST: ingest an uploaded file (Phase 2).
    upload = request.FILES.get("file")
    if not upload:
        return JsonResponse({"error": "file required (multipart 'file')"}, status=400)
    try:
        from .ingest import ingest_file

        doc = ingest_file(agent, upload)
        return JsonResponse(
            {"id": doc.id, "filename": doc.filename, "chunks": doc.chunks.count()},
            status=201,
        )
    except Exception as exc:  # noqa: BLE001
        return JsonResponse({"error": str(exc)}, status=500)
