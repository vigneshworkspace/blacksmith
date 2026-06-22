/* Blacksmith — Voice mode (separate voice-agent surface, not chat).
   Tap the orb to open a live fastrtc session:
   Groq Whisper STT -> your saved agent -> Groq TTS, played back.
   GSAP: orb breathing (idle), ripple rings (live), steel glow (speaking).
   One scale animator only — no quickTo war. */
(function () {
  const $ = (id) => document.getElementById(id);
  const stage = $("voice-stage"), orb = $("voice-orb"), orbIcon = $("orb-icon");
  const statusEl = $("voice-status"), captionEl = $("voice-caption");
  const chatScroll = $("chat-scroll"), composer = $("composer");
  const modeChat = $("mode-chat"), modeVoice = $("mode-voice"), quickVoice = $("voice-btn");
  if (!stage || !orb) return;

  const G = (typeof gsap !== "undefined") ? gsap : null;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const CAP = "Voice agent · Groq Whisper + TTS · uses your saved agent";

  // Bulletproof orb fill: set inline so Tailwind's button reset can't strip it.
  const EMBER = "radial-gradient(circle at 50% 36%, #ffe2b0, #ffb24a 34%, #ff7d3b 74%)";
  const STEEL = "radial-gradient(circle at 50% 36%, #cdeaff, #5aa9ff 40%, #1c6fd6 78%)";
  orb.style.backgroundImage = EMBER;

  let pc = null, micStream = null, ac = null, remoteAnalyser = null, raf = null;
  let connected = false;

  // ---- GSAP (scale only via idleTl; rings are separate elements) ----
  let idleTl = null, ringTl = null;
  if (G && !reduce) {
    idleTl = G.timeline({ repeat: -1, yoyo: true, paused: true })
      .to(orb, { scale: 1.05, duration: 1.7, ease: "sine.inOut" });
    // Each ring loops on its own with an offset delay → evenly-spaced ripples
    // (a single staggered timeline on repeat:-1 bunches up after the first cycle).
    ringTl = G.timeline({ paused: true });
    G.utils.toArray("#voice-rings .vring").forEach((r, i) => {
      ringTl.fromTo(r,
        { scale: 0.7, opacity: 0.45 },
        { scale: 2.2, opacity: 0, duration: 2.4, ease: "sine.out", repeat: -1, delay: i * 0.8 }, 0);
    });
    G.set("#voice-rings .vring", { opacity: 0 });
  }
  const idleOn  = () => { if (idleTl) idleTl.play(); };
  const idleOff = () => { if (idleTl) { idleTl.pause(); G.set(orb, { scale: 1 }); } };
  const ringsOn = () => { if (ringTl) ringTl.restart().play(); };
  const ringsOff = () => { if (ringTl) { ringTl.pause(); G.set("#voice-rings .vring", { opacity: 0 }); } };

  const setStatus = (t, cap) => { statusEl.textContent = t; if (cap !== undefined) captionEl.textContent = cap; };
  const setSpeaking = (on) => { stage.classList.toggle("speaking", on); orb.style.backgroundImage = on ? STEEL : EMBER; };

  // ---- speaking detection from the remote stream ----
  function rms(analyser, buf) {
    if (!analyser) return 0;
    analyser.getByteTimeDomainData(buf);
    let s = 0; for (let i = 0; i < buf.length; i++) { const v = (buf[i] - 128) / 128; s += v * v; }
    return Math.sqrt(s / buf.length);
  }
  function meter() {
    const buf = new Uint8Array(remoteAnalyser ? remoteAnalyser.fftSize : 32);
    // Hysteresis + hold: smooth the level, keep "speaking" for 400ms after the
    // last loud frame, and only repaint on a real state change. Raw per-frame
    // thresholding flickered orange<->blue on every syllable gap.
    let speaking = false, smooth = 0, lastLoud = 0;
    const tick = () => {
      smooth = smooth * 0.8 + rms(remoteAnalyser, buf) * 0.2;
      const now = performance.now();
      if (smooth > 0.05) lastLoud = now;
      const want = now - lastLoud < 400;
      if (want !== speaking) {
        speaking = want;
        setSpeaking(speaking);
        setStatus(speaking ? "Speaking…" : "Listening…");
      }
      raf = requestAnimationFrame(tick);
    };
    tick();
  }

  // ---- fastrtc session ----
  async function connect() {
    setStatus("Connecting…", "Allow microphone access");
    orbIcon.textContent = "graphic_eq";
    idleOff();
    const webrtc_id = Math.random().toString(36).slice(2);
    // STUN lets ICE find a routable candidate off-localhost. For NAT/remote use,
    // swap in a TURN config (e.g. fastrtc get_cloudflare_turn_credentials).
    pc = new RTCPeerConnection({ iceServers: [{ urls: "stun:stun.l.google.com:19302" }] });
    micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    micStream.getTracks().forEach((t) => pc.addTrack(t, micStream));
    // REQUIRED by fastrtc: it only starts reading mic audio (and running the VAD)
    // once a data channel exists. Without this the orb connects but stays on
    // "Listening…" forever — audio never reaches the pause detector.
    // We also use it for captions: the server sends {type:"caption",role,text}.
    const dc = pc.createDataChannel("text");
    dc.onmessage = (e) => {
      let m; try { m = JSON.parse(e.data); } catch (_) { return; }
      if (m.type === "caption") captionEl.textContent = (m.role === "user" ? "You: " : "🦙 ") + m.text;
    };

    pc.ontrack = (e) => {
      let a = $("voice-audio");
      if (!a) { a = document.createElement("audio"); a.id = "voice-audio"; a.autoplay = true; document.body.appendChild(a); }
      a.srcObject = e.streams[0];
      try {
        ac = ac || new (window.AudioContext || window.webkitAudioContext)();
        remoteAnalyser = ac.createAnalyser();
        ac.createMediaStreamSource(e.streams[0]).connect(remoteAnalyser);
      } catch (_) {}
    };

    await pc.setLocalDescription(await pc.createOffer());
    // Wait for ICE gathering so the SDP carries candidates (we don't trickle).
    // Without this the server gets a candidate-less offer and never connects —
    // orb sits on "Listening…" forever with no audio reply.
    await new Promise((resolve) => {
      if (pc.iceGatheringState === "complete") return resolve();
      const done = () => { if (pc.iceGatheringState === "complete") { pc.removeEventListener("icegatheringstatechange", done); resolve(); } };
      pc.addEventListener("icegatheringstatechange", done);
      setTimeout(resolve, 3000); // cap: STUN can be slow; send what we have
    });
    const res = await fetch("/voice/webrtc/offer", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sdp: pc.localDescription.sdp, type: pc.localDescription.type, webrtc_id }),
    });
    if (!res.ok) throw new Error("offer failed: " + res.status);
    const ans = await res.json();
    // fastrtc returns HTTP 200 with {status:"failed", meta:{error}} (no sdp) on
    // rejection — surface the real reason instead of a cryptic parse error.
    if (!ans.sdp) throw new Error(ans?.meta?.error || ans?.status || "no SDP answer");
    await pc.setRemoteDescription(ans);

    connected = true;
    ringsOn();
    setStatus("Listening…", "Tap the orb to end");
    if (G && !reduce) meter();
  }

  function disconnect() {
    connected = false;
    if (raf) { cancelAnimationFrame(raf); raf = null; }
    if (pc) { pc.close(); pc = null; }
    if (micStream) { micStream.getTracks().forEach((t) => t.stop()); micStream = null; }
    if (ac) { ac.close().catch(() => {}); ac = null; }
    remoteAnalyser = null;
    const a = $("voice-audio"); if (a) a.srcObject = null;
    setSpeaking(false);
    ringsOff();
    orbIcon.textContent = "mic";
    setStatus("Tap to talk", CAP);
    idleOn();
  }

  async function toggleSession() {
    if (connected) return disconnect();
    try { await connect(); }
    catch (e) { disconnect(); setStatus("Voice unavailable", e.message); }
  }
  orb.addEventListener("click", toggleSession);

  // ---- mode switching ----
  function setMode(next) {
    const voice = next === "voice";
    chatScroll.classList.toggle("hidden", voice);
    composer.classList.toggle("hidden", voice);
    stage.classList.toggle("hidden", !voice);
    stage.classList.toggle("flex", voice);
    if (modeChat) modeChat.classList.toggle("active", !voice);
    if (modeVoice) modeVoice.classList.toggle("active", voice);

    if (voice) {
      setStatus("Tap to talk", CAP);
      if (G && !reduce) G.from([orb, statusEl, captionEl], { autoAlpha: 0, y: 14, duration: 0.4, stagger: 0.07, ease: "power2.out" });
      if (!connected) idleOn();
    } else {
      idleOff();
      if (connected) disconnect();
    }
  }
  if (modeChat) modeChat.addEventListener("click", () => setMode("chat"));
  if (modeVoice) modeVoice.addEventListener("click", () => setMode("voice"));
  if (quickVoice) quickVoice.addEventListener("click", (e) => { e.preventDefault(); setMode("voice"); });

  setMode("chat");  // start in chat
})();
