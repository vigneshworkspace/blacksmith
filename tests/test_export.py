"""Exporter: zip contents + generated code is syntactically valid (boots)."""
import io
import json
import py_compile
import tempfile
import zipfile
from pathlib import Path

import pytest

from agents.models import Agent
from exporter.render import build_export_zip


@pytest.mark.django_db
def test_export_zip_contents_and_compiles():
    agent = Agent.objects.create(name="Zippy", system_prompt="hi")
    agent.tools.create(kind="calculator")
    agent.tools.create(kind="http", name="myapi", config={"url": "https://x.com"})

    data = build_export_zip(agent)
    zf = zipfile.ZipFile(io.BytesIO(data))
    names = set(zf.namelist())
    assert {"main.py", "app.py", "tools.py", "config.json", "requirements.txt", "README.md"} <= names

    # config round-trips
    cfg = json.loads(zf.read("config.json"))
    assert cfg["name"] == "Zippy"
    assert {t["kind"] for t in cfg["tools"]} == {"calculator", "http"}

    # generated main.py uses Python booleans, not JS true/false
    main_src = zf.read("main.py").decode()
    assert '"rag": False' in main_src
    assert ": true" not in main_src and ": false" not in main_src

    # generated main.py + tools.py are valid Python (boot at syntax level)
    with tempfile.TemporaryDirectory() as d:
        for fn in ("main.py", "app.py", "tools.py"):
            p = Path(d) / fn
            p.write_bytes(zf.read(fn))
            py_compile.compile(str(p), doraise=True)


@pytest.mark.django_db
def test_export_includes_rag_when_documents_present():
    from rag.ingest import ingest_bytes

    agent = Agent.objects.create(name="RagExport")
    ingest_bytes(agent, "f.txt", b"unique token ZEBRA88 lives here")

    data = build_export_zip(agent)
    zf = zipfile.ZipFile(io.BytesIO(data))
    names = set(zf.namelist())
    assert {"rag_data.json", "retrieve.py"} <= names

    rag = json.loads(zf.read("rag_data.json"))
    assert rag and "embedding_b64" in rag[0]

    with tempfile.TemporaryDirectory() as d:
        for fn in ("retrieve.py", "app.py"):  # app.py has_rag branch must compile
            p = Path(d) / fn
            p.write_bytes(zf.read(fn))
            py_compile.compile(str(p), doraise=True)
