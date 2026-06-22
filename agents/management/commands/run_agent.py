from django.core.management.base import BaseCommand, CommandError

from agents.models import Agent


class Command(BaseCommand):
    help = 'Chat with an agent from the CLI. Example: run_agent 1 "what is 2+2?"'

    def add_arguments(self, parser):
        parser.add_argument("agent_id", type=int)
        parser.add_argument("message")

    def handle(self, *args, **opts):
        try:
            agent = Agent.objects.get(pk=opts["agent_id"])
        except Agent.DoesNotExist:
            raise CommandError(f"agent #{opts['agent_id']} not found")
        from agents.runner import run_agent_sync
        from agents.views import _rag_context

        try:
            extra = _rag_context(agent, opts["message"])
            reply = run_agent_sync(agent, opts["message"], extra_system=extra)
        except Exception as exc:  # noqa: BLE001
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(reply))
