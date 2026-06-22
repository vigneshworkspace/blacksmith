"""Lightweight dict serializers (no DRF — keep deps minimal)."""


def tool_to_dict(tc):
    return {
        "id": tc.id,
        "kind": tc.kind,
        "name": tc.name,
        "config": tc.config,
        "enabled": tc.enabled,
    }


def agent_to_dict(agent):
    return {
        "id": agent.id,
        "name": agent.name,
        "provider": agent.provider,
        "model": agent.model,
        "base_url": agent.base_url,
        "has_api_key": bool(agent.api_key),  # never expose the key itself
        "system_prompt": agent.system_prompt,
        "memory_enabled": agent.memory_enabled,
        "pattern": agent.pattern,
        "tools": [tool_to_dict(t) for t in agent.tools.all()],
        "documents": [
            {"id": d.id, "filename": d.filename} for d in agent.documents.all()
        ],
        "created_at": agent.created_at.isoformat(),
    }
