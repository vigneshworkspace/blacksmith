"""Voice app mounts the fastrtc routes. No audio/LLM call."""
from voice.stream import build_voice_app, voice_app


def test_voice_app_built():
    assert voice_app is not None, "fastrtc should be installed"


def _all_paths(routes, acc=None):
    acc = acc if acc is not None else set()
    for r in routes:
        p = getattr(r, "path", None)
        if p:
            acc.add(p)
        sub = getattr(r, "routes", None) or getattr(
            getattr(r, "original_router", None), "routes", None
        )
        if sub:
            _all_paths(sub, acc)
    return acc


def test_voice_routes_mounted():
    app = build_voice_app()
    paths = _all_paths(app.routes)
    assert "/voice/health" in paths
    # fastrtc mounts its WebRTC offer endpoint under the /voice prefix
    assert "/voice/webrtc/offer" in paths, paths
