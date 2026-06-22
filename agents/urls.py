"""Agents REST routes, mounted under /api/ by blacksmith.urls."""
from django.urls import path

from . import views
from rag import views as rag_views

urlpatterns = [
    path("agents/", views.agents_list),
    path("agents/<int:agent_id>/", views.agent_detail),
    path("agents/<int:agent_id>/tools/", views.agent_tools),
    path("agents/<int:agent_id>/tools/<int:tool_id>/", views.tool_detail),
    path("agents/<int:agent_id>/export/", views.agent_export),
    # RAG document upload (Phase 2)
    path("agents/<int:agent_id>/documents/", rag_views.documents),
]
