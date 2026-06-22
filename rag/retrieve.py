"""Retrieve top-k document chunks for a query and format them as context."""
from __future__ import annotations

from .models import Chunk


def retrieve_context(agent, query: str, k: int = 4) -> str:
    """Return the top-k most similar chunks for `agent`, formatted for the
    system prompt. Returns '' if the agent has no chunks."""
    import numpy as np

    rows = list(Chunk.objects.filter(document__agent=agent))
    if not rows:
        return ""

    from .ingest import embed_texts

    q = embed_texts([query])[0]
    mat = np.stack([np.frombuffer(bytes(r.embedding), dtype="float32") for r in rows])

    # cosine similarity
    qn = q / (np.linalg.norm(q) + 1e-9)
    mn = mat / (np.linalg.norm(mat, axis=1, keepdims=True) + 1e-9)
    scores = mn @ qn
    top = np.argsort(scores)[::-1][:k]

    snippets = [rows[i].text for i in top]
    joined = "\n\n---\n\n".join(snippets)
    return (
        "Use the following retrieved context to answer. If it is not relevant, "
        "answer normally.\n\n<context>\n" + joined + "\n</context>"
    )
