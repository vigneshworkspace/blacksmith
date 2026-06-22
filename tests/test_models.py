import pytest

from agents.models import Agent, ToolConfig


@pytest.mark.django_db
def test_agent_defaults():
    a = Agent.objects.create(name="Test")
    assert a.provider == "groq"
    assert a.model == "llama-3.3-70b-versatile"
    assert a.pattern == "single"
    assert a.memory_enabled is False


@pytest.mark.django_db
def test_tool_relation():
    a = Agent.objects.create(name="Test")
    ToolConfig.objects.create(agent=a, kind="calculator")
    assert a.tools.count() == 1
    assert a.tools.first().enabled is True
