from django.core.management.base import BaseCommand

from agents.models import Agent


class Command(BaseCommand):
    help = "List all agents and their tools."

    def handle(self, *args, **opts):
        agents = Agent.objects.all()
        if not agents:
            self.stdout.write("no agents yet — create one with create_agent")
            return
        for a in agents:
            tools = ", ".join(t.kind for t in a.tools.filter(enabled=True)) or "(none)"
            self.stdout.write(
                f"#{a.id}  {a.name}  [{a.model}, {a.pattern}]  tools: {tools}"
            )
