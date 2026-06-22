"""Core domain models for Blacksmith agents."""
from django.db import models


class Agent(models.Model):
    """A configurable AI agent: prompt + provider/model + tools + pattern."""

    PATTERN_CHOICES = [
        ("single", "Single (ReAct)"),
        ("react", "ReAct"),
        ("reflect", "Reflect"),
        ("debate", "Debate"),
        ("self_spawn", "Self-spawning"),
    ]

    name = models.CharField(max_length=200)
    provider = models.CharField(max_length=50, default="groq")  # groq/openai/anthropic/openai_compat
    model = models.CharField(max_length=120, default="llama-3.3-70b-versatile")
    api_key = models.TextField(blank=True, default="")  # user-supplied; blank=use server Groq key
    base_url = models.CharField(max_length=400, blank=True, default="")  # for OpenAI-compatible
    system_prompt = models.TextField(blank=True, default="You are a helpful assistant.")
    memory_enabled = models.BooleanField(default=False)
    pattern = models.CharField(max_length=20, choices=PATTERN_CHOICES, default="single")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} (#{self.pk})"


class ToolConfig(models.Model):
    """One tool attached to an agent. `config` holds kind-specific settings
    (e.g. an http tool's url/method/headers)."""

    KIND_CHOICES = [
        ("web_search", "Web Search"),
        ("wikipedia", "Wikipedia"),
        ("weather", "Weather"),
        ("calculator", "Calculator"),
        ("http", "Custom HTTP"),
    ]

    agent = models.ForeignKey(Agent, related_name="tools", on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    name = models.CharField(max_length=120, blank=True)
    config = models.JSONField(default=dict, blank=True)
    enabled = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name or self.kind} -> {self.agent_id}"


class ChatSession(models.Model):
    """A live playground session bound to one agent."""

    agent = models.ForeignKey(Agent, related_name="sessions", on_delete=models.CASCADE)
    session_key = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.session_key


class Message(models.Model):
    """A single chat turn within a session."""

    ROLE_CHOICES = [
        ("user", "user"),
        ("assistant", "assistant"),
        ("system", "system"),
        ("tool", "tool"),
    ]

    session = models.ForeignKey(ChatSession, related_name="messages", on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"
