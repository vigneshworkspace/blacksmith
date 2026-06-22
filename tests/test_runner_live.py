"""Live Groq smoke test. Skipped unless GROQ_API_KEY is set (costs a call)."""
import os

import pytest

from agents.models import Agent

pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="set GROQ_API_KEY to run the live Groq smoke test",
)


@pytest.mark.django_db
def test_calculator_agent_answers():
    from agents.runner import run_agent_sync

    agent = Agent.objects.create(name="Live", system_prompt="Use the calculator tool.")
    agent.tools.create(kind="calculator")
    reply = run_agent_sync(agent, "What is 21 * 2? Use the calculator.")
    assert "42" in reply
