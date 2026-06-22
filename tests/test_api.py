"""REST API round-trip — no LLM (uses Django test client)."""
import json

import pytest

from agents.models import Agent


@pytest.mark.django_db
def test_agent_crud_and_tools(client):
    # create
    r = client.post(
        "/api/agents/",
        data=json.dumps({"name": "API Bot", "model": "llama-3.3-70b-versatile"}),
        content_type="application/json",
    )
    assert r.status_code == 201
    aid = r.json()["id"]

    # list
    r = client.get("/api/agents/")
    assert r.status_code == 200
    assert any(a["id"] == aid for a in r.json())

    # add tool
    r = client.post(
        f"/api/agents/{aid}/tools/",
        data=json.dumps({"kind": "calculator"}),
        content_type="application/json",
    )
    assert r.status_code == 201
    tid = r.json()["id"]

    # toggle tool off
    r = client.patch(
        f"/api/agents/{aid}/tools/{tid}/",
        data=json.dumps({"enabled": False}),
        content_type="application/json",
    )
    assert r.status_code == 200
    assert r.json()["enabled"] is False

    # patch agent prompt
    r = client.patch(
        f"/api/agents/{aid}/",
        data=json.dumps({"system_prompt": "be terse"}),
        content_type="application/json",
    )
    assert r.json()["system_prompt"] == "be terse"


@pytest.mark.django_db
def test_export_returns_zip(client):
    a = Agent.objects.create(name="Exportable")
    a.tools.create(kind="calculator")
    r = client.get(f"/api/agents/{a.id}/export/")
    assert r.status_code == 200
    assert r["Content-Type"] == "application/zip"
    body = b"".join(r.streaming_content) if r.streaming else r.content
    assert body[:2] == b"PK"  # zip magic
