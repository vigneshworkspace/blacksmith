/* Blacksmith playground — wires the UI to the Django backend.
   REST for config/CRUD/export; WebSocket for live streaming chat + config sync. */

// ---- tiny helpers ----------------------------------------------------------
const $ = (id) => document.getElementById(id);
const api = (path, opts = {}) =>
  fetch(path, { headers: { "Content-Type": "application/json" }, ...opts }).then((r) => r.json());

function uuid() {
  return "s-" + Math.random().toString(36).slice(2) + Date.now().toString(36);
}

const state = {
  agentId: localStorage.getItem("bs_agent_id") || null,
  sessionKey: localStorage.getItem("bs_session") || uuid(),
  ws: null,
  streamingEl: null, // current assistant bubble being filled
};
localStorage.setItem("bs_session", state.sessionKey);

// ---- theme -----------------------------------------------------------------
const themeToggle = $("theme-toggle");
const themeIcon = $("theme-icon");
const appContainer = $("app-container");
function applyTheme(isLight) {
  appContainer.classList.toggle("light", isLight);
  themeIcon.textContent = isLight ? "light_mode" : "dark_mode";
}
themeToggle.addEventListener("change", () => {
  applyTheme(themeToggle.checked);
  localStorage.setItem("bs_theme", themeToggle.checked ? "light" : "dark");
});
themeToggle.checked = localStorage.getItem("bs_theme") === "light"; // restore choice across reloads
applyTheme(themeToggle.checked);

// ---- settings modal --------------------------------------------------------
const openSettings = (e) => {
  if (e) e.preventDefault();
  $("settings-panel").classList.remove("hidden");
};
const closeSettings = () => $("settings-panel").classList.add("hidden");
$("settings-link").addEventListener("click", openSettings);
$("help-link").addEventListener("click", openSettings); // Help reuses the settings/info panel
$("close-settings").addEventListener("click", closeSettings);
// Close on backdrop click (clicking the dimmed area outside the dialog).
$("settings-panel").addEventListener("click", (e) => {
  if (e.target === $("settings-panel")) closeSettings();
});

// ---- chat log rendering ----------------------------------------------------
const chatLog = $("chat-log");
function bubble(role, text, label) {
  const wrap = document.createElement("div");
  wrap.className = "flex chat-message " + (role === "user" ? "justify-end" : "justify-start");
  const col = document.createElement("div");
  col.className = "flex flex-col space-y-1 " + (role === "user" ? "items-end" : "items-start");
  if (label) {
    const l = document.createElement("div");
    l.className = "text-[10px] uppercase tracking-wide text-[var(--primary)] font-semibold";
    l.textContent = label;
    col.appendChild(l);
  }
  const msg = document.createElement("div");
  msg.className =
    "p-3 rounded-lg max-w-xl text-sm whitespace-pre-wrap break-words " +
    (role === "user"
      ? "bg-[var(--primary)] text-[var(--on-primary)]"
      : "bg-[var(--surface)] text-[var(--on-surface)] shadow-sm");
  msg.textContent = text;
  col.appendChild(msg);
  wrap.appendChild(col);
  chatLog.appendChild(wrap);
  chatLog.scrollTop = chatLog.scrollHeight;
  return msg;
}

// ---- WebSocket -------------------------------------------------------------
function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/playground/${state.sessionKey}/`);
  ws.onmessage = (ev) => {
    const data = JSON.parse(ev.data);
    if (data.type === "node") {
      // a new agent/node is speaking — start a fresh labeled bubble
      state.streamingEl = null;
      state.nodeLabel = data.name && data.name !== "agent" ? data.name : null;
    } else if (data.type === "token") {
      if (!state.streamingEl) state.streamingEl = bubble("assistant", "", state.nodeLabel);
      state.streamingEl.textContent += data.text;
      chatLog.scrollTop = chatLog.scrollHeight;
    } else if (data.type === "done") {
      state.streamingEl = null;
      state.nodeLabel = null;
    } else if (data.type === "config") {
      renderAgent(data.agent); // live config push (other tabs / tool changes)
    } else if (data.type === "error") {
      bubble("assistant", "⚠ " + data.error);
      state.streamingEl = null;
    }
  };
  ws.onclose = () => setTimeout(connectWS, 1500); // auto-reconnect
  state.ws = ws;
}
connectWS();

function wsSend(obj) {
  const send = () => state.ws.send(JSON.stringify(obj));
  if (state.ws && state.ws.readyState === WebSocket.OPEN) send();
  else state.ws.addEventListener("open", send, { once: true });
}

// ---- agent config ----------------------------------------------------------
function collectConfig() {
  return {
    name: $("name").value || "Untitled Agent",
    system_prompt: $("system-prompt").value || "You are a helpful assistant.",
    provider: $("provider-select").value,
    model: $("model-input").value || "llama-3.3-70b-versatile",
    api_key: $("api-key-input").value, // blank on PATCH = keep existing key
    base_url: $("base-url-input").value,
    memory_enabled: $("memory").checked,
    pattern: $("pattern-select") ? $("pattern-select").value : "single",
  };
}

// Each provider's sane default model — switching provider must not leave a model
// string that the new provider can't serve (e.g. Anthropic + a Groq llama model).
const PROVIDER_DEFAULT_MODEL = {
  groq: "llama-3.3-70b-versatile",
  openai: "gpt-4o-mini",
  anthropic: "claude-3-5-sonnet-latest",
};
const KNOWN_DEFAULT_MODELS = new Set(Object.values(PROVIDER_DEFAULT_MODEL));

// Show the Base URL field only for OpenAI-compatible endpoints.
function syncProviderUI() {
  const p = $("provider-select").value;
  $("base-url-input").classList.toggle("hidden", p !== "openai_compat");
  $("api-key-input").placeholder =
    p === "groq" ? "API key (blank = server Groq key)" : "API key (required)";
}
$("provider-select").addEventListener("change", () => {
  syncProviderUI();
  const p = $("provider-select").value;
  // Swap in the provider's default model, but keep a user-typed custom one.
  const modelEl = $("model-input");
  if (PROVIDER_DEFAULT_MODEL[p] && (modelEl.value === "" || KNOWN_DEFAULT_MODELS.has(modelEl.value))) {
    modelEl.value = PROVIDER_DEFAULT_MODEL[p];
  }
  if (state.agentId) {
    wsSend({
      type: "config_update", agent_id: state.agentId,
      patch: { provider: p, model: modelEl.value },
    });
  }
});

function renderAgent(agent) {
  if (!agent) return;
  state.agentId = agent.id;
  localStorage.setItem("bs_agent_id", agent.id);
  if ($("name").value === "") $("name").value = agent.name;
  if ($("system-prompt").value === "") $("system-prompt").value = agent.system_prompt;
  if (agent.provider) $("provider-select").value = agent.provider;
  if (agent.model) $("model-input").value = agent.model;
  if (agent.base_url) $("base-url-input").value = agent.base_url;
  if (agent.has_api_key) $("api-key-input").placeholder = "API key saved ✓ (blank = keep)";
  if ($("pattern-select") && agent.pattern) $("pattern-select").value = agent.pattern;
  $("memory").checked = agent.memory_enabled;
  syncProviderUI();
  renderTools(agent.tools || []);
}

// Live pattern switch (applies next turn, no reload).
if ($("pattern-select")) {
  $("pattern-select").addEventListener("change", async function () {
    await ensureAgent();
    wsSend({ type: "config_update", agent_id: state.agentId, patch: { pattern: this.value } });
  });
}

async function ensureAgent() {
  if (state.agentId) return state.agentId;
  const agent = await api("/api/agents/", { method: "POST", body: JSON.stringify(collectConfig()) });
  renderAgent(agent);
  return state.agentId;
}

// Save: create or update.
$("save-agent").addEventListener("click", async () => {
  if (state.agentId) {
    const agent = await api(`/api/agents/${state.agentId}/`, {
      method: "PATCH",
      body: JSON.stringify(collectConfig()),
    });
    renderAgent(agent);
  } else {
    await ensureAgent();
  }
});

// Live prompt sync: push system_prompt edits over WS (no reload, applies next turn).
let promptTimer;
$("system-prompt").addEventListener("input", () => {
  if (!state.agentId) return;
  clearTimeout(promptTimer);
  promptTimer = setTimeout(() => {
    wsSend({
      type: "config_update",
      agent_id: state.agentId,
      patch: { system_prompt: $("system-prompt").value },
    });
  }, 400);
});

// Download exported backend.
$("download-agent").addEventListener("click", async () => {
  const id = await ensureAgent();
  window.location.href = `/api/agents/${id}/export/`;
});

// Delete agent.
$("delete-agent").addEventListener("click", async () => {
  if (!state.agentId) return;
  await fetch(`/api/agents/${state.agentId}/`, { method: "DELETE" });
  state.agentId = null;
  localStorage.removeItem("bs_agent_id");
  selectedTools.innerHTML = "";
});

// New chat session (wired to both the sidebar-header button and the bottom icon).
function startNewChat() {
  state.sessionKey = uuid();
  localStorage.setItem("bs_session", state.sessionKey);
  chatLog.innerHTML = "";
  bubble("assistant", "New session. How can I help?");
  // Detach auto-reconnect before closing so the old socket doesn't spawn a duplicate.
  if (state.ws) { state.ws.onclose = null; state.ws.close(); }
  connectWS();
}
$("new-chat").addEventListener("click", startNewChat);
if ($("new-chat-top")) $("new-chat-top").addEventListener("click", startNewChat);

// ---- tools -----------------------------------------------------------------
const selectedTools = $("selected-tools");
function renderTools(tools) {
  selectedTools.innerHTML = "";
  tools.forEach((t) => {
    if (!t.enabled) return;
    const div = document.createElement("div");
    div.className =
      "inline-flex items-center px-2 py-1 bg-[var(--primary)] text-[var(--on-primary)] rounded-full text-xs";
    div.innerHTML = `${t.name || t.kind} <span class="ml-1 cursor-pointer hover:text-red-300">&times;</span>`;
    div.querySelector("span").addEventListener("click", () => {
      wsSend({ type: "config_update", agent_id: state.agentId, tool: { id: t.id, delete: true } });
    });
    selectedTools.appendChild(div);
  });
}

// Map the existing dropdown's display labels to backend tool kinds.
const TOOL_KIND_MAP = {
  "Web Search": "web_search",
  Calculator: "calculator",
  "API Connector": "http",
  "Custom Tool": "http",
  "Python Interpreter": "calculator",
  Wikipedia: "wikipedia",
  Weather: "weather",
};

$("tool-select").addEventListener("change", async function () {
  const raw = this.value;
  this.value = "";
  if (!raw) return;
  const kind = TOOL_KIND_MAP[raw] || raw;
  let cfg = {};
  if (kind === "http") {
    const url = prompt("HTTP tool URL (e.g. https://api.example.com/search):");
    if (!url) return;
    cfg = { url, method: "GET", param: "q" };
  }
  await ensureAgent();
  wsSend({
    type: "config_update",
    agent_id: state.agentId,
    tool: { kind, name: kind, config: cfg, enabled: true },
  });
});

// ---- send chat -------------------------------------------------------------
const chatInput = $("chat-input");
async function sendChat() {
  const text = chatInput.value.trim();
  if (!text) return;
  await ensureAgent();
  bubble("user", text);
  chatInput.value = "";
  chatInput.style.height = "auto";
  state.streamingEl = null;
  wsSend({ type: "chat", agent_id: state.agentId, message: text });
}
$("chat-send").addEventListener("click", sendChat);
chatInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendChat();
  }
});

// ---- RAG document upload ---------------------------------------------------
const fileUpload = $("file-upload");
if (fileUpload) {
  const docList = document.createElement("div");
  docList.id = "rag-docs";
  docList.className = "mt-2 text-xs text-[var(--on-surface-variant)] space-y-1";
  (fileUpload.closest(".accordion-content") || fileUpload.parentElement).appendChild(docList);
  fileUpload.addEventListener("change", async () => {
    const id = await ensureAgent();
    for (const f of fileUpload.files) {
      const row = document.createElement("div");
      row.textContent = "⏳ " + f.name;
      docList.appendChild(row);
      const fd = new FormData();
      fd.append("file", f);
      try {
        const j = await fetch(`/api/agents/${id}/documents/`, { method: "POST", body: fd }).then((r) => r.json());
        row.textContent = j.error ? `⚠ ${f.name}: ${j.error}` : `✓ ${j.filename} (${j.chunks} chunks)`;
      } catch (e) {
        row.textContent = "⚠ " + f.name;
      }
    }
    fileUpload.value = "";
  });
}

// ---- boot: load existing agent if any -------------------------------------
if (state.agentId) {
  api(`/api/agents/${state.agentId}/`)
    .then((agent) => {
      if (agent && agent.id) renderAgent(agent);
      else {
        state.agentId = null;
        localStorage.removeItem("bs_agent_id");
      }
    })
    .catch(() => {});
}
