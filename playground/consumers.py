"""Live playground WebSocket.

A client connects to /ws/playground/<session_key>/ and exchanges JSON:

  -> {"type": "chat", "agent_id": 1, "message": "hi"}
  <- {"type": "node", "name": "agent"}        # which agent/node is speaking
  <- {"type": "token", "text": "He"} ...      # streamed tokens
  <- {"type": "done"}

  -> {"type": "config_update", "agent_id": 1, "patch": {"system_prompt": "..."}}
  -> {"type": "config_update", "agent_id": 1, "tool": {"id": 3, "enabled": false}}
  <- {"type": "config", "agent": {...}}        # broadcast to every client in the group

Config changes are persisted and broadcast to the whole session group, so all
open tabs reflect them instantly and the very next chat turn uses the new
config — no reload.
"""
import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer


class PlaygroundConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.session_key = self.scope["url_route"]["kwargs"]["session_key"]
        self.group = f"session_{self.session_key}"
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            data = json.loads(text_data or "{}")
        except json.JSONDecodeError:
            await self._send({"type": "error", "error": "invalid json"})
            return

        kind = data.get("type")
        if kind == "chat":
            await self._handle_chat(data)
        elif kind == "config_update":
            await self._handle_config(data)
        else:
            await self._send({"type": "error", "error": f"unknown type {kind!r}"})

    # --- chat -------------------------------------------------------------
    async def _handle_chat(self, data):
        agent_id = data.get("agent_id")
        message = (data.get("message") or "").strip()
        if not agent_id or not message:
            await self._send({"type": "error", "error": "agent_id and message required"})
            return
        try:
            graph, history = await self._prepare(agent_id, message)
        except Exception as exc:  # noqa: BLE001
            await self._send({"type": "error", "error": str(exc)})
            return

        from agents.runner import stream_graph

        full = []
        try:
            async for event in stream_graph(graph, message, history):
                if event["type"] == "token":
                    full.append(event["text"])
                await self._send(event)
        except Exception as exc:  # noqa: BLE001
            await self._send({"type": "error", "error": str(exc)})
            return
        await self._persist(agent_id, message, "".join(full))
        await self._send({"type": "done"})

    @database_sync_to_async
    def _prepare(self, agent_id, query):
        """All ORM happens here (sync thread): fetch agent, RAG context, history,
        and build the graph. Returns (graph, history)."""
        from agents.models import Agent, ChatSession
        from agents.runner import build_agent
        from agents.views import _rag_context

        agent = Agent.objects.get(pk=agent_id)
        extra = _rag_context(agent, query)
        graph = build_agent(agent, extra_system=extra)

        history = []
        if agent.memory_enabled:
            sess = ChatSession.objects.filter(session_key=self.session_key).first()
            if sess:
                history = [
                    {"role": m.role, "content": m.content}
                    for m in sess.messages.all()
                    if m.role in ("user", "assistant")
                ]
        return graph, history

    @database_sync_to_async
    def _persist(self, agent_id, user_text, assistant_text):
        from agents.models import Agent, ChatSession, Message

        agent = Agent.objects.get(pk=agent_id)
        if not agent.memory_enabled:
            return
        sess, _ = ChatSession.objects.get_or_create(
            session_key=self.session_key, defaults={"agent": agent}
        )
        Message.objects.create(session=sess, role="user", content=user_text)
        Message.objects.create(session=sess, role="assistant", content=assistant_text)

    # --- config -----------------------------------------------------------
    async def _handle_config(self, data):
        agent_id = data.get("agent_id")
        if not agent_id:
            await self._send({"type": "error", "error": "agent_id required"})
            return
        try:
            agent_dict = await self._apply_config(agent_id, data)
        except Exception as exc:  # noqa: BLE001
            await self._send({"type": "error", "error": str(exc)})
            return
        # broadcast to every client in this session
        await self.channel_layer.group_send(
            self.group, {"type": "config.broadcast", "agent": agent_dict}
        )

    @database_sync_to_async
    def _apply_config(self, agent_id, data):
        from agents.models import Agent, ToolConfig
        from agents.serializers import agent_to_dict

        agent = Agent.objects.get(pk=agent_id)
        patch = data.get("patch") or {}
        for field in ("system_prompt", "model", "pattern", "name", "provider", "base_url"):
            if field in patch:
                setattr(agent, field, patch[field])
        if patch.get("api_key"):
            agent.api_key = patch["api_key"]
        if "memory_enabled" in patch:
            agent.memory_enabled = bool(patch["memory_enabled"])
        agent.save()

        tool = data.get("tool")
        if tool:
            if tool.get("delete") and tool.get("id"):
                ToolConfig.objects.filter(pk=tool["id"], agent=agent).delete()
            elif tool.get("id"):
                tc = ToolConfig.objects.get(pk=tool["id"], agent=agent)
                if "enabled" in tool:
                    tc.enabled = bool(tool["enabled"])
                tc.save()
            elif tool.get("kind"):
                ToolConfig.objects.create(
                    agent=agent,
                    kind=tool["kind"],
                    name=tool.get("name", ""),
                    config=tool.get("config", {}),
                    enabled=tool.get("enabled", True),
                )
        return agent_to_dict(agent)

    async def config_broadcast(self, event):
        await self._send({"type": "config", "agent": event["agent"]})

    # --- util -------------------------------------------------------------
    async def _send(self, obj):
        await self.send(text_data=json.dumps(obj))
