# Blacksmith

A live AI **Agent Playground**. Configure an agent, wire up a Tool Store, chat
with it live (config changes apply mid-session — no reload), plug in your own
documents for RAG, run multi-agent reasoning patterns, talk to it by voice, and
**download the exact runnable backend** for your session.

Powered by **Groq** for inference, **LangGraph** for agents, **Django + Channels**
for the live backend, **fastembed** for local RAG, and **fastrtc** for voice.

## Features

- **Agent config** — name, system prompt, Groq model, memory.
- **Tool Store** — Web Search (DuckDuckGo), Wikipedia, Weather (open-meteo),
  Calculator (safe), and custom HTTP tools. No keys needed except Groq.
- **Live chat** — token streaming over WebSocket. Edit the prompt or toggle a
  tool and it applies on the next turn instantly, across every open tab.
- **RAG** — upload PDF/TXT/DOCX; chunked + embedded locally (fastembed, no extra
  key) and retrieved into context.
- **Multi-agent patterns** — ReAct, Reflect (self-critique), Debate, and a
  Self-spawning supervisor (LangGraph). The chat shows which agent is speaking.
- **Voice** — talk to your agent (Groq Whisper STT → agent → Groq TTS).
- **Download backend** — export a standalone FastAPI project (tools + RAG data)
  that reproduces your session. Sharable and portable.
- **CLI** — do everything without a browser via `manage.py` commands.

## Quick start

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/) (or plain pip).

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt

cp .env.example .env          # add GROQ_API_KEY (https://console.groq.com/keys)

.venv/Scripts/python.exe manage.py migrate

# Run with uvicorn (NOT runserver — see note below)
.venv/Scripts/python.exe -m uvicorn blacksmith.asgi:application --reload
```

Open <http://127.0.0.1:8000/> for the playground, `/landing` for the marketing
page, `/admin/` for the Django admin.

> **Why uvicorn, not `runserver`?** The app is ASGI (WebSockets + voice). We do
> not use `daphne` because it pulls in `twisted`/`zope.interface`, which clashes
> with `gradio` (a fastrtc dependency) on Python 3.14. `uvicorn` avoids that and
> serves HTTP + WebSocket + the voice routes in one process.

## CLI

```bash
python manage.py create_agent --name "Support Bot" --model llama-3.3-70b-versatile \
  --system-prompt "You are a helpful support agent."
python manage.py add_tool 1 calculator
python manage.py add_tool 1 web_search
python manage.py ingest_doc 1 handbook.pdf          # RAG
python manage.py run_agent 1 "what is 21*2?"        # chat (needs GROQ_API_KEY)
python manage.py export_agent 1 --out support.zip   # standalone backend
python manage.py list_agents
```

## Architecture

```
Browser ── HTTP/REST ──► Django (agents, RAG, export)
        ── WebSocket ──► Channels consumer (live streaming chat + config sync)
        ── WebRTC ─────► fastrtc voice stream  ──► Groq STT/agent/TTS
                                   │
                          Groq (LLM) · LangGraph (patterns) · fastembed (RAG)
```

- `blacksmith/` — project (settings, asgi path-dispatch, urls, ws routing)
- `agents/` — models, Tool Store, runner, REST API, management commands
- `playground/` — live WebSocket consumer
- `rag/` — ingest (parse→chunk→embed) + retrieval
- `multiagent/` — ReAct / Reflect / Debate / Self-spawn graph builders
- `voice/` — fastrtc stream (mounted under `/voice`)
- `exporter/` — renders a session into a standalone FastAPI zip
- `static/` — frontend (vanilla HTML/Tailwind/JS)

## Tests

```bash
.venv/Scripts/python.exe -m pytest
```

The live Groq smoke test is skipped unless `GROQ_API_KEY` is set. Voice requires
your Groq account to have access to the TTS model (`playai-tts`).

## Notes

- **Dev only.** The JSON API is CSRF-exempt and unauthenticated, and `DEBUG=1`.
  Add auth/CSRF and lock down before any deployment.
- API keys never touch the browser — Groq runs server-side from `.env`.
