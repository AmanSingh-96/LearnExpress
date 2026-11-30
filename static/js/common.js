/* Shared helpers for every LearnExpress page. Plain JavaScript, no build step. */

const API = {
  async request(path, options = {}) {
    const init = { method: options.method || "GET", headers: {} };
    if (options.body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    }
    let response;
    try {
      response = await fetch(path, init);
    } catch (err) {
      throw new Error("Can't reach the LearnExpress server. Is it running?");
    }
    let data = null;
    try {
      data = await response.json();
    } catch (_) {
      /* empty body */
    }
    if (!response.ok) throw new Error((data && data.error) || `Request failed (${response.status})`);
    return data;
  },
  get(path) {
    return this.request(path);
  },
  post(path, body) {
    return this.request(path, { method: "POST", body });
  },
  patch(path, body) {
    return this.request(path, { method: "PATCH", body });
  },
};

/* Build DOM elements safely: text is always inserted as text, never parsed as HTML. */
function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "text") el.textContent = value;
    else if (key === "svg") el.innerHTML = value; // only our own constant icon markup
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

function $(selector, root = document) {
  return root.querySelector(selector);
}

const ICONS = {
  mic: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/></svg>',
  stop: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="7" y="7" width="10" height="10" rx="2"/></svg>',
  speaker: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/><path d="M18.5 5.5a9 9 0 0 1 0 13"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 5 5 9-10"/></svg>',
  cross: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M6 6l12 12M18 6 6 18"/></svg>',
  retry: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/></svg>',
  link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/></svg>',
};

function icon(name) {
  return h("span", { class: "icon", "aria-hidden": "true", svg: ICONS[name] });
}

function toast(message, kind = "info") {
  let box = $("#toasts");
  if (!box) {
    box = h("div", { id: "toasts", class: "toasts", role: "status", "aria-live": "polite" });
    document.body.append(box);
  }
  const item = h("div", { class: `toast toast-${kind}`, text: message });
  box.append(item);
  setTimeout(() => item.classList.add("leaving"), 3200);
  setTimeout(() => item.remove(), 3700);
}

/* Full-screen "please wait" layer while the AI examiner is thinking. */
function busy(message) {
  const old = $("#busy");
  if (old) old.remove();
  if (!message) return;
  document.body.append(
    h("div", { id: "busy", class: "busy", role: "alert" },
      h("div", { class: "busy-box" }, h("div", { class: "spinner" }), message))
  );
}

/* Key ideas are written as "Title :: phrase / phrase"; students and teachers see the title. */
function ideaTitle(keyPoint) {
  if (keyPoint.includes("::")) return keyPoint.split("::")[0].trim();
  return keyPoint.split("/")[0].trim();
}

function clarityBadge(clarity, words) {
  const names = words || { clear: "Clear", partial: "Partly clear", unclear: "Not clear yet" };
  const kind = { clear: "badge-ok", partial: "badge-warn", unclear: "badge-bad" }[clarity] || "";
  return h("span", { class: `badge ${kind}`, text: names[clarity] || clarity });
}

function clarityForScore(score) {
  if (score >= 7.5) return "clear";
  if (score >= 4) return "partial";
  return "unclear";
}

function formatWhen(iso) {
  return new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

function formatSeconds(total) {
  const s = Math.max(0, Math.round(total || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/* Server status, fetched once per page: { mode: "ai" | "demo", model, transcription }. null = offline. */
let healthRequest = null;
function getHealth() {
  if (!healthRequest) healthRequest = API.get("/api/health").catch(() => null);
  return healthRequest;
}

/* Header badge: tells users (and judges) whether the AI examiner or demo mode is running. */
async function showModeBadge() {
  const badge = $("#mode-badge");
  if (!badge) return;
  try {
    const health = await getHealth();
    if (!health) throw new Error("offline");
    if (health.mode === "ai") {
      badge.textContent = "AI examiner on";
      badge.title = `Model: ${health.model}`;
      badge.className = "badge badge-ok";
    } else {
      badge.textContent = "Demo mode";
      badge.title = "No API key set, so a built-in keyword check is used. Add LLM_API_KEY to switch on the AI examiner.";
      badge.className = "badge badge-warn";
    }
  } catch (_) {
    badge.textContent = "Server offline";
    badge.className = "badge badge-bad";
  }
}

document.addEventListener("DOMContentLoaded", showModeBadge);
