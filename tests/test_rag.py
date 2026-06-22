"""RAG ingest + retrieval. Uses the real local embedder (downloads model once)."""
import pytest

from agents.models import Agent
from rag.ingest import chunk_text, ingest_bytes
from rag.retrieve import retrieve_context


def test_chunk_text_overlap():
    chunks = chunk_text("abcdefghij" * 200, size=800, overlap=120)
    assert len(chunks) >= 2
    assert all(chunks)


def test_chunk_text_empty():
    assert chunk_text("   ") == []


@pytest.mark.django_db
def test_ingest_and_retrieve_finds_unique_fact():
    agent = Agent.objects.create(name="RAG Bot")
    doc = ingest_bytes(
        agent,
        "facts.txt",
        b"The project mascot is a creature named MAGENTAUNICORN42. "
        b"It guards the secret vault on the seventh floor.",
    )
    assert doc.chunks.count() >= 1

    ctx = retrieve_context(agent, "what is the project mascot called?")
    assert "MAGENTAUNICORN42" in ctx


@pytest.mark.django_db
def test_retrieve_empty_when_no_docs():
    agent = Agent.objects.create(name="Empty")
    assert retrieve_context(agent, "anything") == ""
