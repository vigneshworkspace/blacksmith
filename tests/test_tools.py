"""Tool Store unit tests — no network, no LLM."""
from agents.tools import _make_http_tool, build_tools_from_configs, calculator


def test_calculator_math():
    assert calculator.func("2 + 2 * 10") == "22"
    assert calculator.func("(3 + 4) ** 2") == "49"


def test_calculator_rejects_code_execution():
    # Security path: must NOT execute arbitrary code, returns an error string.
    out = calculator.func("__import__('os').system('echo pwned')")
    assert "error" in out.lower()
    out2 = calculator.func("open('x')")
    assert "error" in out2.lower()


def test_build_tools_from_configs_selects_enabled():
    configs = [
        {"kind": "calculator", "enabled": True},
        {"kind": "wikipedia", "enabled": False},
        {"kind": "weather", "enabled": True},
    ]
    tools = build_tools_from_configs(configs)
    assert len(tools) == 2  # calculator + weather; wikipedia disabled


def test_http_tool_builds():
    t = _make_http_tool({"name": "myapi", "url": "https://example.com", "param": "q"})
    assert t.name == "myapi"
