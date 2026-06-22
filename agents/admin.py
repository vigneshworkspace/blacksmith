from django.contrib import admin

from .models import Agent, ChatSession, Message, ToolConfig


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "provider", "model", "pattern", "created_at")


admin.site.register(ToolConfig)
admin.site.register(ChatSession)
admin.site.register(Message)
