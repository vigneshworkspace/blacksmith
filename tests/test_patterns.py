"""Multi-agent graph construction — topology only, no LLM call.

Uses a dummy GROQ_API_KEY so ChatGroq instantiates (no network until invoke).
"""
import pytest

from agents.models import Agent


@pytest.fixture
def dummy_key(settings):
    settings.GROQ_API_KEY = "dummy-key-for-construction"


def _nodes(graph):
    return set(graph.get_graph().nodes.keys())


@pytest.mark.django_db
def test_reflect_graph_nodes(dummy_key):
    from agents.runner import build_agent

    agent = Agent.objects.create(name="R", pattern="reflect")
    nodes = _nodes(build_agent(agent))
    assert {"generate", "reflect", "revise"} <= nodes


@pytest.mark.django_db
def test_debate_graph_nodes(dummy_key):
    from agents.runner import build_agent

    agent = Agent.objects.create(name="D", pattern="debate")
    nodes = _nodes(build_agent(agent))
    assert {"debater_a", "debater_b", "judge"} <= nodes


@pytest.mark.django_db
def test_self_spawn_spawns_workers(dummy_key):
    from agents.runner import build_agent

    agent = Agent.objects.create(name="S", pattern="self_spawn")
    agent.tools.create(kind="web_search")
    agent.tools.create(kind="calculator")
    nodes = _nodes(build_agent(agent))
    assert "supervisor" in nodes
    assert "researcher" in nodes  # spawned because a web_search tool exists
    assert "worker" in nodes


@pytest.mark.django_db
def test_react_is_default(dummy_key):
    from agents.runner import build_agent

    agent = Agent.objects.create(name="A", pattern="single")
    nodes = _nodes(build_agent(agent))
    assert "agent" in nodes  # langgraph prebuilt react node
