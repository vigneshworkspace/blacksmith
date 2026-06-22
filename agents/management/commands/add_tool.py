import json

from django.core.management.base import BaseCommand, CommandError

from agents.models import Agent, ToolConfig


class Command(BaseCommand):
    help = "Attach a tool to an agent. Example: add_tool 1 calculator"

    def add_arguments(self, parser):
        parser.add_argument("agent_id", type=int)
        parser.add_argument(
            "kind",
            choices=["web_search", "wikipedia", "weather", "calculator", "http"],
        )
        parser.add_argument("--name", default="")
        parser.add_argument("--config", default="{}", help="JSON config (for http tools)")

    def handle(self, *args, **opts):
        try:
            agent = Agent.objects.get(pk=opts["agent_id"])
        except Agent.DoesNotExist:
            raise CommandError(f"agent #{opts['agent_id']} not found")
        try:
            config = json.loads(opts["config"])
        except json.JSONDecodeError as exc:
            raise CommandError(f"bad --config json: {exc}")
        tc = ToolConfig.objects.create(
            agent=agent, kind=opts["kind"], name=opts["name"], config=config
        )
        self.stdout.write(self.style.SUCCESS(f"Added {tc.kind} (#{tc.id}) to {agent.name}"))
