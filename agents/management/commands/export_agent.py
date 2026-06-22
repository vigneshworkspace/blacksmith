from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from agents.models import Agent


class Command(BaseCommand):
    help = "Export an agent as a standalone FastAPI zip. Example: export_agent 1 --out bob.zip"

    def add_arguments(self, parser):
        parser.add_argument("agent_id", type=int)
        parser.add_argument("--out", default="blacksmith_export.zip")

    def handle(self, *args, **opts):
        try:
            agent = Agent.objects.get(pk=opts["agent_id"])
        except Agent.DoesNotExist:
            raise CommandError(f"agent #{opts['agent_id']} not found")
        from exporter.render import build_export_zip

        data = build_export_zip(agent)
        out = Path(opts["out"])
        out.write_bytes(data)
        self.stdout.write(self.style.SUCCESS(f"Wrote {out} ({len(data)} bytes)"))
