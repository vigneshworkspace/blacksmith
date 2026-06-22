"""JSON REST API for agents, tools, run, and code export.

CSRF is exempted because this is a token-less local-dev JSON API consumed by
the playground frontend over fetch/WebSocket. Lock this down before any real
deployment (add auth + CSRF or a session/token scheme).
"""
import json

from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import Agent, ToolConfig
from .serializers import agent_to_dict, tool_to_dict


def _body(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body)
    except json.JSONDecodeError:
        return {}


@csrf_exempt
@require_http_methods(["GET", "POST"])
def agents_list(request):
    if request.method == "GET":
        return JsonResponse([agent_to_dict(a) for a in Agent.objects.all()], safe=False)
    data = _body(request)
    agent = Agent.objects.create(
        name=data.get("name", "Untitled Agent"),
        provider=data.get("provider", "groq"),
        model=data.get("model", "llama-3.3-70b-versatile"),
        api_key=data.get("api_key", ""),
        base_url=data.get("base_url", ""),
        system_prompt=data.get("system_prompt", "You are a helpful assistant."),
        memory_enabled=bool(data.get("memory_enabled", False)),
        pattern=data.get("pattern", "single"),
    )
    return JsonResponse(agent_to_dict(agent), status=201)


@csrf_exempt
@require_http_methods(["GET", "PATCH", "PUT", "DELETE"])
def agent_detail(request, agent_id):
    agent = get_object_or_404(Agent, pk=agent_id)
    if request.method == "GET":
        return JsonResponse(agent_to_dict(agent))
    if request.method == "DELETE":
        agent.delete()
        return JsonResponse({"deleted": True})
    data = _body(request)
    for field in ("name", "provider", "model", "base_url", "system_prompt", "pattern"):
        if field in data:
            setattr(agent, field, data[field])
    # Only overwrite the key when a non-empty value is sent (UI sends blank to keep existing).
    if data.get("api_key"):
        agent.api_key = data["api_key"]
    if "memory_enabled" in data:
        agent.memory_enabled = bool(data["memory_enabled"])
    agent.save()
    return JsonResponse(agent_to_dict(agent))


@csrf_exempt
@require_http_methods(["GET", "POST"])
def agent_tools(request, agent_id):
    agent = get_object_or_404(Agent, pk=agent_id)
    if request.method == "GET":
        return JsonResponse([tool_to_dict(t) for t in agent.tools.all()], safe=False)
    data = _body(request)
    tc = ToolConfig.objects.create(
        agent=agent,
        kind=data.get("kind", "calculator"),
        name=data.get("name", ""),
        config=data.get("config", {}),
        enabled=bool(data.get("enabled", True)),
    )
    return JsonResponse(tool_to_dict(tc), status=201)


@csrf_exempt
@require_http_methods(["PATCH", "DELETE"])
def tool_detail(request, agent_id, tool_id):
    tc = get_object_or_404(ToolConfig, pk=tool_id, agent_id=agent_id)
    if request.method == "DELETE":
        tc.delete()
        return JsonResponse({"deleted": True})
    data = _body(request)
    for field in ("kind", "name", "config"):
        if field in data:
            setattr(tc, field, data[field])
    if "enabled" in data:
        tc.enabled = bool(data["enabled"])
    tc.save()
    return JsonResponse(tool_to_dict(tc))


def _rag_context(agent, query: str) -> str:
    """Return retrieved RAG context (Phase 2) or '' if none/unavailable."""
    if not agent.documents.exists():
        return ""
    try:
        from rag.retrieve import retrieve_context

        return retrieve_context(agent, query)
    except Exception:  # noqa: BLE001 — RAG optional
        return ""


@require_http_methods(["GET"])
def agent_export(request, agent_id):
    """Download a standalone runnable FastAPI backend for this agent."""
    agent = get_object_or_404(Agent, pk=agent_id)
    from exporter.render import build_export_zip

    data = build_export_zip(agent)
    resp = HttpResponse(data, content_type="application/zip")
    safe = "".join(c for c in agent.name if c.isalnum() or c in "-_") or "agent"
    resp["Content-Disposition"] = f'attachment; filename="blacksmith_{safe}.zip"'
    return resp
