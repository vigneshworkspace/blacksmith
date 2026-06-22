from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from agents.models import Agent


class Command(BaseCommand):
    help = "Ingest a document into an agent's RAG store. Example: ingest_doc 1 notes.pdf"

    def add_arguments(self, parser):
        parser.add_argument("agent_id", type=int)
        parser.add_argument("path")

    def handle(self, *args, **opts):
        try:
            agent = Agent.objects.get(pk=opts["agent_id"])
        except Agent.DoesNotExist:
            raise CommandError(f"agent #{opts['agent_id']} not found")
        path = Path(opts["path"])
        if not path.exists():
            raise CommandError(f"file not found: {path}")
        try:
            from rag.ingest import ingest_path

            doc = ingest_path(agent, path)
        except Exception as exc:  # noqa: BLE001
            raise CommandError(str(exc))
        self.stdout.write(
            self.style.SUCCESS(f"Ingested {doc.filename}: {doc.chunks.count()} chunks")
        )
