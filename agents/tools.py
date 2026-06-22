"""Blacksmith Tool Store.

Each public factory returns a LangChain tool (via @tool). `build_tools(agent)`
turns an agent's enabled ToolConfig rows into a list of tools to hand to the
LangGraph ReAct agent.

Tools that need no API key: calculator (local), weather (open-meteo),
wikipedia (public), web_search (DuckDuckGo via ddgs), http (user-defined).
"""
from __future__ import annotations

import ast
import operator

import httpx
from langchain_core.tools import StructuredTool, tool

# --- calculator: safe arithmetic, NO eval ---------------------------------

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _safe_eval(node):
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("only numeric constants allowed")
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError(f"unsupported expression: {ast.dump(node)}")


@tool
def calculator(expression: str) -> str:
    """Evaluate a basic arithmetic expression (e.g. '2 + 2 * 10', '(3+4)**2').
    Supports + - * / // % ** and parentheses only. No variables or functions."""
    try:
        tree = ast.parse(expression, mode="eval")
        return str(_safe_eval(tree))
    except Exception as exc:  # noqa: BLE001 — surface the reason to the LLM
        return f"calculator error: {exc}"


# --- wikipedia -------------------------------------------------------------

@tool
def wikipedia(query: str) -> str:
    """Look up a topic on Wikipedia and return a short summary."""
    try:
        import wikipedia as wiki

        return wiki.summary(query, sentences=4)
    except Exception as exc:  # noqa: BLE001
        return f"wikipedia error: {exc}"


# --- weather (open-meteo, no key) -----------------------------------------

@tool
def weather(location: str) -> str:
    """Get current weather for a place name (city/region). No API key needed."""
    try:
        geo = httpx.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1},
            timeout=15,
        ).json()
        results = geo.get("results") or []
        if not results:
            return f"no location found for '{location}'"
        place = results[0]
        wx = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,wind_speed_10m,relative_humidity_2m",
            },
            timeout=15,
        ).json()
        cur = wx.get("current", {})
        return (
            f"{place['name']}, {place.get('country', '')}: "
            f"{cur.get('temperature_2m')}°C, "
            f"humidity {cur.get('relative_humidity_2m')}%, "
            f"wind {cur.get('wind_speed_10m')} km/h"
        )
    except Exception as exc:  # noqa: BLE001
        return f"weather error: {exc}"


# --- web search (DuckDuckGo via ddgs) -------------------------------------

@tool
def web_search(query: str) -> str:
    """Search the web (DuckDuckGo) and return the top results."""
    try:
        from ddgs import DDGS

        with DDGS() as ddgs:
            hits = list(ddgs.text(query, max_results=5))
        if not hits:
            return "no results"
        return "\n\n".join(
            f"{h.get('title', '')}\n{h.get('href', '')}\n{h.get('body', '')}" for h in hits
        )
    except Exception as exc:  # noqa: BLE001
        return f"web_search error: {exc}"


# --- custom HTTP tool (user-defined) --------------------------------------

def _make_http_tool(cfg: dict) -> StructuredTool:
    """Build a tool from a ToolConfig.config dict:
    {name, description, url, method, headers, send_as ('query'|'json'|'path')}.
    The LLM passes a single `input` string used as the query/body/path value."""
    name = cfg.get("name") or "http_tool"
    description = cfg.get("description") or f"Call {cfg.get('url', 'an HTTP endpoint')}."
    url = cfg.get("url", "")
    method = (cfg.get("method") or "GET").upper()
    headers = cfg.get("headers") or {}
    send_as = cfg.get("send_as") or "query"
    param = cfg.get("param") or "q"

    def _call(input: str = "") -> str:
        try:
            target = url
            kwargs = {"headers": headers, "timeout": 20}
            if send_as == "path":
                target = url.rstrip("/") + "/" + input.lstrip("/")
            elif send_as == "json":
                kwargs["json"] = {param: input}
            else:  # query
                kwargs["params"] = {param: input}
            resp = httpx.request(method, target, **kwargs)
            return resp.text[:4000]  # size cap
        except Exception as exc:  # noqa: BLE001
            return f"http tool error: {exc}"

    return StructuredTool.from_function(func=_call, name=name, description=description)


# --- registry --------------------------------------------------------------

_STATIC_TOOLS = {
    "calculator": calculator,
    "wikipedia": wikipedia,
    "weather": weather,
    "web_search": web_search,
}


def build_tools_from_configs(configs) -> list:
    """Build tools from plain dicts: [{kind, name, config, enabled}, ...].

    Shared by the live app and the exported standalone backend so there is one
    source of truth for tool behavior.
    """
    tools = []
    for tc in configs:
        if not tc.get("enabled", True):
            continue
        kind = tc.get("kind")
        if kind in _STATIC_TOOLS:
            tools.append(_STATIC_TOOLS[kind])
        elif kind == "http":
            cfg = dict(tc.get("config") or {})
            cfg.setdefault("name", tc.get("name") or "http_tool")
            tools.append(_make_http_tool(cfg))
    return tools


def build_tools(agent) -> list:
    """Return the list of LangChain tools for an agent's enabled ToolConfigs."""
    configs = [
        {"kind": tc.kind, "name": tc.name, "config": tc.config, "enabled": tc.enabled}
        for tc in agent.tools.all()
    ]
    return build_tools_from_configs(configs)
