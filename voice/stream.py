"""Voice: fastrtc audio stream wired to Groq Whisper (STT) + Groq TTS.

Exposes `voice_app` — a FastAPI app with fastrtc routes mounted under /voice.
blacksmith.asgi dispatches /voice/* here; everything else stays on Django.

The voice handler talks to the most-recently-updated agent (so the agent you
just configured in the UI is the one you speak to).
ponytail: latest-agent is the simple pick; thread an agent_id through the
webrtc_id if per-session voice agents are needed.

Requires GROQ_API_KEY and that the account has access to the TTS model.
"""
from __future__ import annotations

import io
import wave

from django.conf import settings


def _groq():
    from groq import Groq

    return Groq(api_key=settings.GROQ_API_KEY)


def _stt(audio) -> str:
    import numpy as np

    sample_rate, arr = audio
    arr = np.asarray(arr).reshape(-1).astype("int16")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(sample_rate))
        w.writeframes(arr.tobytes())
    buf.seek(0)
    tr = _groq().audio.transcriptions.create(
        model=settings.BLACKSMITH["STT_MODEL"], file=("speech.wav", buf.read())
    )
    return tr.text


_tts_model = None


def _tts_kokoro():
    """Cached fastrtc Kokoro TTS model (local ONNX, no API key/terms).
    Downloads ~few-hundred-MB model on first use."""
    global _tts_model
    if _tts_model is None:
        from fastrtc import get_tts_model

        _tts_model = get_tts_model("kokoro")
    return _tts_model


def _caption(role: str, text: str):
    """Push a caption over the WebRTC data channel the client opened.
    current_channel is set by fastrtc for the duration of the handler call."""
    try:
        import json

        from fastrtc.utils import current_channel

        ch = current_channel.get()
        if ch:
            ch.send(json.dumps({"type": "caption", "role": role, "text": text}))
    except Exception:  # noqa: BLE001 — captions are best-effort
        pass


def _handler(audio):
    """fastrtc ReplyOnPause handler: speech in -> agent -> Kokoro speech out.
    Yields fastrtc-native (sample_rate, float32 ndarray) chunks."""
    from agents.models import Agent
    from agents.runner import run_agent_sync
    from agents.views import _rag_context

    text = _stt(audio)
    _caption("user", text)
    agent = Agent.objects.order_by("-updated_at").first()
    if agent is None:
        reply = "No agent is configured yet. Create one in the playground first."
    else:
        reply = run_agent_sync(agent, text, extra_system=_rag_context(agent, text))
    _caption("assistant", reply)

    # Kokoro streams chunks already in fastrtc's expected format — yield directly.
    for chunk in _tts_kokoro().stream_tts_sync(reply):
        yield chunk


def build_stream():
    """Build the fastrtc Stream (shared by the web /voice app and the phone
    command). Returns None if fastrtc is unavailable so the app still boots."""
    try:
        from fastrtc import ReplyOnPause, Stream
    except Exception:  # noqa: BLE001
        return None

    # ponytail: concurrency_limit defaults to 1 — a single lingering/half-open
    # peer connection then bricks all future offers (server returns a non-SDP
    # "concurrency_limit_reached" JSON). 10 gives a single user room to reconnect.
    # Raise further (or front with a TURN server) for multi-user voice.
    return Stream(
        ReplyOnPause(_handler), modality="audio", mode="send-receive",
        concurrency_limit=10,
    )


def build_voice_app():
    """Build the FastAPI app with the fastrtc stream mounted under /voice.
    Returns None if fastrtc is unavailable so the rest of the app still boots."""
    stream = build_stream()
    if stream is None:
        return None
    from fastapi import FastAPI

    app = FastAPI(title="Blacksmith Voice")
    stream.mount(app, path="/voice")

    @app.get("/voice/health")
    def health():
        return {"voice": "ready", "stt": settings.BLACKSMITH["STT_MODEL"], "tts": "kokoro (fastrtc, local)"}

    return app


voice_app = build_voice_app()
