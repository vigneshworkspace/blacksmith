"""RAG storage: uploaded documents and their embedded chunks.

Embeddings are stored as raw float32 bytes in a BLOB; retrieval (Phase 2)
reads them back with numpy. fastembed is imported lazily inside ingest.py so
Phase 1 has no heavy ML dependency at import time.
"""
from django.db import models

from agents.models import Agent


class Document(models.Model):
    agent = models.ForeignKey(Agent, related_name="documents", on_delete=models.CASCADE)
    filename = models.CharField(max_length=400)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.filename


class Chunk(models.Model):
    document = models.ForeignKey(Document, related_name="chunks", on_delete=models.CASCADE)
    idx = models.IntegerField(default=0)
    text = models.TextField()
    embedding = models.BinaryField()  # float32 vector as bytes

    class Meta:
        ordering = ["idx"]

    def __str__(self):
        return f"{self.document_id}#{self.idx}"
