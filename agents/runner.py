"""Build and run a LangGraph agent from an Agent row, backed by Groq.

Phase 1 supports the single/ReAct pattern. Phase 3 routes non-trivial
`agent.pattern` values to multiagent.patterns; the dispatch hook is already
here so the rest of the stack (REST, CLI, WebSocket) never changes.
"""
from __future__ import annotations

from django.conf import settings


def _require(key: str, provider: str) -> str:
    if not key:
        raise RuntimeError(
            f"No API key for provider '{provider}'. Enter one in the agent config "
            "(or set GROQ_API_KEY in .env for the default Groq provider)."
        )
    return key


def make_model(agent):
    """Build a LangChain chat model for the agent's provider.

    Providers: groq (default; falls back to server GROQ_API_KEY), openai,
    anthropic, openai_compat (any OpenAI-compatible endpoint via base_url).
    The user supplies their own api_key/base_url per agent.
    """
    provider = (agent.provider or "groq").lower()
    user_key = (agent.api_key or "").strip()

    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(model=agent.model, api_key=_require(user_key or settings.GROQ_API_KEY, "groq"))

    if provider in ("openai", "openai_compat"):
        from langchain_openai import ChatOpenAI

        kwargs = {"model": agent.model, "api_key": _require(user_key, provider)}
        if agent.base_url:
            kwargs["base_url"] = agent.base_url
        return ChatOpenAI(**kwargs)

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=agent.model, api_key=_require(user_key, "anthropic"))

    raise RuntimeError(f"unknown provider: {provider!r}")


def build_agent(agent, extra_system: str = ""):
    """Compile a runnable graph for the agent.

    `extra_system` is appended to the system prompt (used by RAG in Phase 2).
    """
    from .tools import build_tools

    system = agent.system_prompt or "You are a helpful assistant."
    if extra_system:
        system = f"{system}\n\n{extra_system}"

    pattern = agent.pattern or "single"
    if pattern in ("single", "react"):
        from langgraph.prebuilt import create_react_agent

        return create_react_agent(make_model(agent), build_tools(agent), prompt=system)

    # Phase 3 patterns (reflect / debate / self_spawn).
    from multiagent.patterns import build_pattern

    return build_pattern(agent, system)


def _to_messages(user_text: str, history=None):
    return list(history or []) + [{"role": "user", "content": user_text}]


def run_agent_sync(agent, user_text: str, history=None, extra_system: str = "") -> str:
    """Run the agent and return the final assistant text (blocking)."""
    graph = build_agent(agent, extra_system=extra_system)
    result = graph.invoke({"messages": _to_messages(user_text, history)})
    final = result["messages"][-1]
    return getattr(final, "content", str(final))


async def stream_graph(graph, user_text: str, history=None):
    """Stream a *prebuilt* graph (no ORM access — safe in async consumers).

    Yields dicts: {"type": "token", "text": ...} for content and
    {"type": "node", "name": ...} when a new graph node/agent starts speaking
    (the latter drives the multi-agent trace in Phase 3).
    """
    last_node = None
    async for chunk, metadata in graph.astream(
        {"messages": _to_messages(user_text, history)}, stream_mode="messages"
    ):
        node = (metadata or {}).get("langgraph_node")
        if node and node != last_node:
            last_node = node
            yield {"type": "node", "name": node}
        text = getattr(chunk, "content", "")
        if text:
            yield {"type": "token", "text": text}
