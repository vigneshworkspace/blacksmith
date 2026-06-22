"""Render a live agent session into a standalone, runnable FastAPI project zip.

The exported project reuses Blacksmith's own `agents/tools.py` verbatim (one
source of truth) plus an embedded agent config, so the downloaded backend
reproduces the session exactly — tools and (Phase 2) RAG data included.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from django.conf import settings
from jinja2 import Environment, FileSystemLoader, select_autoescape

_TEMPLATES = Path(__file__).resolve().parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATES)),
    autoescape=select_autoescape(disabled_extensions=("j2",), default=False),
    keep_trailing_newline=True,
)


def _agent_config(agent) -> dict:
    return {
        "name": agent.name,
        "model": agent.model,
        "system_prompt": agent.system_prompt,
        "pattern": agent.pattern,
        "tools": [
            {"kind": t.kind, "name": t.name, "config": t.config, "enabled": t.enabled}
            for t in agent.tools.all()
        ],
    }


def _rag_payload(agent):
    """Return (chunks_json, has_rag). Chunks carry base64 float32 embeddings.
    Empty when the agent has no documents or RAG isn't available."""
    import base64

    from rag.models import Chunk

    return [
        {
            "text": ch.text,
            "embedding_b64": base64.b64encode(bytes(ch.embedding)).decode(),
        }
        for ch in Chunk.objects.filter(document__agent=agent)
    ]


def build_export_zip(agent) -> bytes:
    """Build the export and return the zip as bytes."""
    config = _agent_config(agent)
    chunks = _rag_payload(agent)
    has_rag = bool(chunks)

    ctx = {
        "agent_name": agent.name,
        "embed_model": settings.BLACKSMITH["EMBED_MODEL"],
        "has_rag": has_rag,
    }

    main_py = _env.get_template("main.py.j2").render(**ctx)
    app_py = _env.get_template("app.py.j2").render(**ctx)
    requirements = _env.get_template("requirements.txt.j2").render(**ctx)
    readme = _env.get_template("README.md.j2").render(**ctx)
    env_example = "GROQ_API_KEY=your-groq-api-key-here\n"

    tools_src = (settings.BASE_DIR / "agents" / "tools.py").read_text(encoding="utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("main.py", main_py)
        z.writestr("app.py", app_py)
        z.writestr("config.json", json.dumps(config, indent=2))
        z.writestr("tools.py", tools_src)
        z.writestr("requirements.txt", requirements)
        z.writestr("README.md", readme)
        z.writestr(".env.example", env_example)
        if has_rag:
            z.writestr("rag_data.json", json.dumps(chunks))
            z.writestr("retrieve.py", _env.get_template("retrieve.py.j2").render(**ctx))
    return buf.getvalue()
