"""Live WebSocket config-sync test — no LLM.

Validates that a config_update is persisted and broadcast to the session group
(the 'millisecond reflection, no reload' contract)."""
import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator

from blacksmith.asgi import application


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_config_update_is_persisted_and_broadcast():
    from agents.models import Agent

    agent = await database_sync_to_async(Agent.objects.create)(name="WS Bot")

    comm = WebsocketCommunicator(application, "/ws/playground/test-sess/")
    connected, _ = await comm.connect()
    assert connected

    await comm.send_json_to(
        {
            "type": "config_update",
            "agent_id": agent.id,
            "patch": {"system_prompt": "be very terse"},
            "tool": {"kind": "calculator"},
        }
    )
    resp = await comm.receive_json_from(timeout=5)
    assert resp["type"] == "config"
    assert resp["agent"]["system_prompt"] == "be very terse"
    assert any(t["kind"] == "calculator" for t in resp["agent"]["tools"])

    # persisted
    fresh = await database_sync_to_async(Agent.objects.get)(pk=agent.id)
    assert fresh.system_prompt == "be very terse"

    await comm.disconnect()
