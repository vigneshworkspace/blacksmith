from django.core.management.base import BaseCommand

from agents.models import Agent


class Command(BaseCommand):
    help = "Create an agent. Example: create_agent --name Bob --model llama-3.3-70b-versatile"

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)
        parser.add_argument("--provider", default="groq")
        parser.add_argument("--model", default="llama-3.3-70b-versatile")
        parser.add_argument("--system-prompt", default="You are a helpful assistant.")
        parser.add_argument(
            "--pattern",
            default="single",
            choices=["single", "react", "reflect", "debate", "self_spawn"],
        )

    def handle(self, *args, **opts):
        agent = Agent.objects.create(
            name=opts["name"],
            provider=opts["provider"],
            model=opts["model"],
            system_prompt=opts["system_prompt"],
            pattern=opts["pattern"],
        )
        self.stdout.write(self.style.SUCCESS(f"Created agent #{agent.id}: {agent.name}"))
