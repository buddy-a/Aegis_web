"use strict";
// PROJECT AEGIS web client. Plain JavaScript, no build step, no outside libraries.
// It talks to the same server that serves it, so there is no CORS setup.
// The sign-in token lives in sessionStorage: it is cleared when the tab closes.

const TOKEN_KEY = "aegis_token";
const THEME_KEY = "aegis_theme";
const ROLE_RANK = { viewer: 0, analyst: 1, admin: 2 };
const state = { username: null, role: null, tab: "home", flash: null };

// ---------- small helpers ----------

function el(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "on") for (const [ev, fn] of Object.entries(value)) node.addEventListener(ev, fn);
    else if (key === "text") node.textContent = value;
    else node.setAttribute(key, value === true ? "" : String(value));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function when(iso) {
  const d = new Date(iso);
  return isNaN(d) ? String(iso) : d.toLocaleString();
}

function bytes(n) {
  if (n < 1024) return n + " B";
  if (n < 1048576) return (n / 1024).toFixed(1) + " KB";
  return (n / 1048576).toFixed(1) + " MB";
}

function atLeast(role) { return (ROLE_RANK[state.role] ?? -1) >= ROLE_RANK[role]; }

function empty(title, message) {
  return el("div", { class: "empty" }, el("strong", { text: title }), message ? el("div", { text: message }) : null);
}

function loading(rows = 3) {
  const box = el("div", { "aria-busy": "true" });
  for (let i = 0; i < rows; i++) box.append(el("div", { class: "skeleton" }));
  return box;
}

function tile(value, label) {
  return el("div", { class: "tile" }, el("div", { class: "tile-value", text: String(value) }), el("div", { class: "tile-label", text: label }));
}

function flash(message, isError = false) {
  state.flash = { message, isError };
}

function flashNode() {
  if (!state.flash) return null;
  const f = state.flash;
  state.flash = null;
  return el("div", { class: "flash " + (f.isError ? "bad" : "ok"), role: "status", text: f.message });
}

// ---------- API ----------

class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

function getToken() {
  try { return sessionStorage.getItem(TOKEN_KEY); } catch (_) { return null; }
}

function setToken(value) {
  try {
    if (value) sessionStorage.setItem(TOKEN_KEY, value);
    else sessionStorage.removeItem(TOKEN_KEY);
  } catch (_) { /* storage blocked: the session simply lasts until refresh */ }
}

function detailOf(data, status) {
  const d = data && data.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x.msg).join("; ");
  return "Request failed (" + status + ")";
}

async function api(path, opts = {}) {
  const { method = "GET", body, form, raw = false, auth = true } = opts;
  const headers = {};
  if (auth && getToken()) headers["Authorization"] = "Bearer " + getToken();
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(path, { method, headers, body: payload, cache: "no-store" });
  } catch (_) {
    throw new ApiError("Cannot reach the server. Check your connection.", 0);
  }
  if (res.status === 401 && auth) {
    setToken(null);
    flash("Your session ended. Please sign in again.", true);
    render();
    throw new ApiError("Session expired.", 401);
  }
  if (raw) {
    if (!res.ok) {
      const data = await res.json().catch(() => null);
      throw new ApiError(detailOf(data, res.status), res.status);
    }
    return res;
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(detailOf(data, res.status), res.status);
  return data;
}

async function downloadCsv(dataset) {
  try {
    const res = await api(`/api/exports/${dataset}.csv`, { raw: true });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = el("a", { href: url, download: `${dataset}.csv` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (err) {
    flash(err.message, true);
    render();
  }
}

async function downloadFile(path, filename) {
  try {
    const res = await api(path, { raw: true });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = el("a", { href: url, download: filename });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (err) {
    flash(err.message, true);
    render();
  }
}

// ---------- theme ----------

function applyTheme(mode) {
  document.documentElement.dataset.theme = mode;
  try { localStorage.setItem(THEME_KEY, mode); } catch (_) { /* optional */ }
}

function currentTheme() {
  return document.documentElement.dataset.theme || "dark";
}

// ---------- sign in ----------

function loginView() {
  const mfaWrap = el("div", { hidden: true },
    el("label", { for: "mfa" }, "Authenticator code or recovery code"),
    el("input", { id: "mfa", name: "mfa", autocomplete: "one-time-code", inputmode: "text", maxlength: "16" }));
  const error = el("div", { class: "flash bad", role: "alert", hidden: true });
  const form = el("form", {
    class: "card",
    on: {
      submit: async (e) => {
        e.preventDefault();
        error.hidden = true;
        const body = { username: form.username.value.trim(), password: form.password.value };
        if (!mfaWrap.hidden && form.mfa.value.trim()) body.mfa_code = form.mfa.value.trim();
        try {
          const data = await api("/api/auth/login", { method: "POST", body, auth: false });
          setToken(data.access_token);
          await loadMe();
          state.tab = "home";
          render();
        } catch (err) {
          if (err.message === "mfa_required") {
            mfaWrap.hidden = false;
            form.mfa.focus();
            error.textContent = "Enter the 6-digit code from your authenticator app.";
          } else {
            error.textContent = err.message;
          }
          error.hidden = false;
        }
      },
    },
  },
    el("h1", { text: "Sign in" }),
    el("label", { for: "username" }, "Username"),
    el("input", { id: "username", name: "username", autocomplete: "username", required: true }),
    el("label", { for: "password" }, "Password"),
    el("input", { id: "password", name: "password", type: "password", autocomplete: "current-password", required: true }),
    mfaWrap,
    error,
    el("div", { class: "row" }, el("button", { class: "primary", type: "submit" }, "Sign in")),
    el("p", { class: "muted" }, "No self-registration. An admin creates accounts."),
    el("button", { class: "ghost", type: "button", on: { click: () => { state.tab = "reset"; render(); } } }, "Forgot password? Use a reset code"));
  return form;
}

function resetView() {
  const error = el("div", { class: "flash bad", role: "alert", hidden: true });
  const form = el("form", {
    class: "card",
    on: {
      submit: async (e) => {
        e.preventDefault();
        error.hidden = true;
        if (form.new_password.value !== form.repeat.value) {
          error.textContent = "Passwords do not match.";
          error.hidden = false;
          return;
        }
        try {
          await api("/api/auth/password/reset", {
            method: "POST", auth: false,
            body: { username: form.username.value.trim(), code: form.code.value.trim(), new_password: form.new_password.value },
          });
          flash("Password changed. Sign in with the new one.");
          state.tab = "login";
          render();
        } catch (err) {
          error.textContent = err.message;
          error.hidden = false;
        }
      },
    },
  },
    el("h1", { text: "Reset password" }),
    el("p", { class: "muted", text: "Ask an admin for a reset code. It works once and expires after 15 minutes." }),
    el("label", { for: "r-username" }, "Username"),
    el("input", { id: "r-username", name: "username", required: true }),
    el("label", { for: "r-code" }, "Reset code"),
    el("input", { id: "r-code", name: "code", required: true, minlength: "6" }),
    el("label", { for: "r-pass" }, "New password (12+ characters)"),
    el("input", { id: "r-pass", name: "new_password", type: "password", minlength: "12", required: true, autocomplete: "new-password" }),
    el("label", { for: "r-repeat" }, "Repeat new password"),
    el("input", { id: "r-repeat", name: "repeat", type: "password", required: true, autocomplete: "new-password" }),
    error,
    el("div", { class: "row" }, el("button", { class: "primary", type: "submit" }, "Set new password")),
    el("button", { class: "ghost", type: "button", on: { click: () => { state.tab = "login"; render(); } } }, "Back to sign in"));
  return form;
}

async function loadMe() {
  const me = await api("/api/auth/me");
  state.username = me.username;
  state.role = me.role;
}

// ---------- views ----------

async function homeView() {
  const since = new Date(Date.now() - 86400000).toISOString();
  const [summary, day] = await Promise.all([
    api("/api/command/summary"),
    api("/api/notifications?since=" + encodeURIComponent(since)).catch(() => null),
  ]);
  const wrap = el("div");
  wrap.append(el("h1", { text: "Command Center" }));
  wrap.append(el("h2", { text: "Last 24 hours" }));
  if (day) {
    wrap.append(el("div", { class: "tiles" },
      tile(day.high_alerts, "High alerts"), tile(day.major_quakes, "Quakes M6+"), tile(day.news, "New headlines")));
  } else {
    wrap.append(el("p", { class: "muted", text: "Could not load the last 24 hours. Refresh to try again." }));
  }
  wrap.append(el("h2", { text: "Overview" }));
  wrap.append(el("div", { class: "tiles" },
    tile(summary.total_events, "Events"), tile(summary.demo_events, "Demo"), tile(summary.by_category.length, "Categories")));
  if (summary.demo_events > 0) {
    wrap.append(el("p", { class: "warn", text: `DEMO DATA: ${summary.demo_events} of ${summary.total_events} events are sample rows.` }));
  }
  if (summary.total_events === 0) {
    wrap.append(empty("No events yet", "On the server, run: python -m app.seed"));
  }
  wrap.append(el("h2", { text: "By category" }));
  if (summary.by_category.length === 0) {
    wrap.append(el("p", { class: "muted", text: "No categories yet." }));
  } else {
    const list = el("ul", { class: "list" });
    for (const c of summary.by_category) {
      list.append(el("li", { class: "row" }, el("span", { class: "grow", text: c.category.toUpperCase() }), el("strong", { text: String(c.count) })));
    }
    wrap.append(el("div", { class: "card" }, list));
  }
  wrap.append(el("h2", { text: "Latest events" }));
  if (summary.latest.length === 0) {
    wrap.append(empty("Nothing to show yet", "Events appear here once a feed or the seed script adds them."));
  } else {
    const list = el("ul", { class: "list" });
    for (const e of summary.latest) {
      list.append(el("li", {},
        el("div", { text: e.title }),
        el("div", { class: "muted", text: `${e.category.toUpperCase()} · ${e.source_name} · ${when(e.occurred_at)}${e.is_demo ? " · demo" : ""}` })));
    }
    wrap.append(el("div", { class: "card" }, list));
  }
  return wrap;
}

async function alertsView() {
  const wrap = el("div");
  wrap.append(el("h1", { text: "Alerts and news" }));
  const [alerts, news] = await Promise.all([
    api("/api/cyber/alerts"),
    api("/api/news?limit=50"),
  ]);

  wrap.append(el("h2", { text: "Cyber alerts" }));
  wrap.append(el("p", { class: "muted", text: alerts.disclaimer }));
  if (alerts.total_logs === 0) {
    wrap.append(empty("No logs imported yet", "Analysts and admins can paste login logs below."));
  } else {
    wrap.append(el("div", { class: "tiles" },
      tile(alerts.counts.high, "High"), tile(alerts.counts.medium, "Medium"), tile(alerts.counts.low, "Low")));
    if (alerts.alerts.length === 0) {
      wrap.append(el("p", { class: "muted", text: "No alerts from the imported logs." }));
    }
    for (const a of alerts.alerts) {
      const sev = a.severity === "high" ? "bad" : a.severity === "medium" ? "warn" : "muted";
      wrap.append(el("div", { class: "card" },
        el("div", { class: "row" }, el("span", { class: "badge " + sev, text: a.severity.toUpperCase() }), el("strong", { text: a.title })),
        el("p", { text: a.description }),
        el("p", { class: "muted", text: "Recommended: " + a.recommendation }),
        el("p", { class: "muted", text: `${a.username ? "user " + a.username : ""}${a.ip_address ? " · ip " + a.ip_address : ""} · ${a.count} events` })));
    }
  }
  if (atLeast("analyst")) {
    const text = el("textarea", { id: "logs", placeholder: '[{"timestamp":"2026-12-01T10:00:00Z","username":"ops","ip_address":"10.0.0.5","outcome":"failure"}]' });
    const msg = el("div", { class: "muted" });
    wrap.append(el("h2", { text: "Import login logs (JSON list)" }), text,
      el("div", { class: "row" }, el("button", {
        class: "primary", type: "button",
        on: {
          click: async () => {
            let entries;
            try { entries = JSON.parse(text.value); } catch (_) { msg.textContent = "That is not valid JSON."; msg.className = "flash bad"; return; }
            const list = Array.isArray(entries) ? entries : entries.entries;
            try {
              const r = await api("/api/cyber/logs", { method: "POST", body: { entries: list } });
              flash(`Imported ${r.accepted} log entries.`);
              render();
            } catch (err) { msg.textContent = err.message; msg.className = "flash bad"; }
          },
        },
      }, "Import logs"), atLeast("analyst") ? el("button", { type: "button", on: { click: () => downloadCsv("alerts") } }, "Download alerts CSV") : null), msg);
  }

  wrap.append(el("h2", { text: "Headlines" }));
  if (atLeast("analyst")) {
    wrap.append(el("div", { class: "row" }, el("button", {
      type: "button",
      on: {
        click: async () => {
          try {
            const r = await api("/api/news/sync", { method: "POST" });
            flash(`Added ${r.inserted} headlines.${r.feeds_failed.length ? " " + r.feeds_failed.length + " feed(s) could not be reached." : ""}`);
          } catch (err) { flash(err.message, true); }
          render();
        },
      },
    }, "Fetch latest headlines")));
  }
  if (news.items.length === 0) {
    wrap.append(empty("No headlines yet", atLeast("analyst") ? "Press the button above to fetch them." : "An analyst or admin fetches them."));
  } else {
    const list = el("ul", { class: "list" });
    for (const n of news.items) {
      list.append(el("li", {},
        el("a", { href: n.link, target: "_blank", rel: "noopener noreferrer", text: n.title }),
        el("div", { class: "muted", text: `${n.source} · ${when(n.published_at)}` })));
    }
    wrap.append(el("div", { class: "card" }, list));
  }
  return wrap;
}

async function documentsView() {
  const wrap = el("div");
  wrap.append(el("h1", { text: "Documents" }));
  const data = await api("/api/documents");
  if (atLeast("analyst")) {
    const input = el("input", { type: "file", accept: ".txt,.md,.csv,.log" });
    wrap.append(el("div", { class: "card" },
      el("label", { text: "Upload a text file (1 MB max)" }), input,
      el("div", { class: "row" }, el("button", {
        class: "primary", type: "button",
        on: {
          click: async () => {
            if (!input.files[0]) { flash("Choose a file first.", true); return render(); }
            const form = new FormData();
            form.append("file", input.files[0]);
            try { await api("/api/documents", { method: "POST", form }); flash("Document uploaded."); }
            catch (err) { flash(err.message, true); }
            render();
          },
        },
      }, "Upload"), el("button", { type: "button", on: { click: () => downloadCsv("documents") } }, "Download CSV"))));
  }
  if (data.items.length === 0) {
    wrap.append(empty("No documents yet", "Upload a text file to pull out emails, links, IP addresses and dates."));
    return wrap;
  }
  const list = el("ul", { class: "list" });
  for (const d of data.items) {
    list.append(el("li", {},
      el("button", {
        class: "ghost", type: "button",
        on: { click: () => openDocument(d.id) },
      }, d.title),
      el("div", { class: "muted", text: `${d.filename} · ${bytes(d.size_bytes)} · ${when(d.created_at)}` })));
  }
  wrap.append(el("div", { class: "card" }, list));
  wrap.append(el("div", { id: "doc-detail" }));
  return wrap;
}

async function openDocument(id) {
  const box = document.getElementById("doc-detail");
  if (!box) return;
  box.replaceChildren(loading(2));
  try {
    const d = await api(`/api/documents/${id}`);
    const section = (title, items) => el("div", {},
      el("strong", { text: `${title} (${items.length})` }),
      items.length ? el("ul", { class: "list" }, items.map((x) => el("li", { text: x }))) : el("p", { class: "muted", text: "None found." }));
    box.replaceChildren(el("div", { class: "card" },
      el("h2", { text: d.title }),
      el("p", { class: "muted", text: d.disclaimer }),
      section("Emails", d.entities.emails),
      section("Links", d.entities.urls),
      section("IP addresses", d.entities.ip_addresses),
      el("h2", { text: "Dates" }),
      d.timeline.length
        ? el("ul", { class: "list" }, d.timeline.map((t) => el("li", {}, el("strong", { text: t.date }), el("div", { class: "muted", text: t.snippet }))))
        : el("p", { class: "muted", text: "No valid YYYY-MM-DD dates found." }),
      el("pre", { text: d.content })));
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    box.replaceChildren(el("div", { class: "flash bad", text: err.message }));
  }
}

async function vaultView() {
  const wrap = el("div");
  wrap.append(el("h1", { text: "Secure Vault" }));
  wrap.append(el("p", { class: "muted", text: "Files are encrypted on the server. Only you and people you share with can see them." }));
  const data = await api("/api/vault/files");
  if (atLeast("analyst")) {
    const file = el("input", { type: "file" });
    const category = el("select", {},
      ...["evidence", "reports", "contacts", "other"].map((c) => el("option", { value: c, text: c })));
    wrap.append(el("div", { class: "card" },
      el("label", { text: "Store a file (5 MB max)" }), file,
      el("label", { text: "Category" }), category,
      el("div", { class: "row" }, el("button", {
        class: "primary", type: "button",
        on: {
          click: async () => {
            if (!file.files[0]) { flash("Choose a file first.", true); return render(); }
            const form = new FormData();
            form.append("file", file.files[0]);
            form.append("category", category.value);
            try { await api("/api/vault/files", { method: "POST", form }); flash("File stored."); }
            catch (err) { flash(err.message, true); }
            render();
          },
        },
      }, "Store file"))));
  }
  if (data.items.length === 0) {
    wrap.append(empty("Vault is empty", "Stored files appear here."));
    return wrap;
  }
  for (const f of data.items) {
    const shareInput = el("input", { placeholder: "username to share with", maxlength: "64" });
    const card = el("div", { class: "card" },
      el("div", { class: "row" }, el("strong", { class: "grow", text: f.filename }), el("span", { class: "badge", text: f.category })),
      el("div", { class: "muted", text: `${bytes(f.size_bytes)} · owner ${f.owner} · ${when(f.created_at)}` }),
      el("div", { class: "row" }, el("button", {
        type: "button",
        on: { click: () => downloadFile(`/api/vault/files/${f.id}/download`, f.filename) },
      }, "Download")));
    if (f.is_owner) {
      card.append(el("div", { class: "muted", text: f.shared_with.length ? "Shared with: " + f.shared_with.join(", ") : "Not shared with anyone." }));
      card.append(el("div", { class: "row" }, shareInput, el("button", {
        type: "button",
        on: {
          click: async () => {
            try {
              await api(`/api/vault/files/${f.id}/grants`, { method: "POST", body: { username: shareInput.value.trim() } });
              flash(`Shared with ${shareInput.value.trim()}.`);
            } catch (err) { flash(err.message, true); }
            render();
          },
        },
      }, "Share")));
      for (const user of f.shared_with) {
        card.append(el("div", { class: "row" }, el("span", { class: "grow", text: user }), el("button", {
          type: "button", class: "danger",
          on: {
            click: async () => {
              try {
                await api(`/api/vault/files/${f.id}/grants/${encodeURIComponent(user)}`, { method: "DELETE" });
                flash(`Access removed for ${user}.`);
              } catch (err) { flash(err.message, true); }
              render();
            },
          },
        }, "Remove access")));
      }
      card.append(el("div", { class: "row" }, el("button", {
        type: "button", class: "danger",
        on: {
          click: async () => {
            if (!confirm(`Delete ${f.filename}? This cannot be undone.`)) return;
            try { await api(`/api/vault/files/${f.id}`, { method: "DELETE" }); flash("File deleted."); }
            catch (err) { flash(err.message, true); }
            render();
          },
        },
      }, "Delete file")));
    }
    wrap.append(card);
  }
  return wrap;
}

async function accountView() {
  const wrap = el("div");
  wrap.append(el("h1", { text: "Account" }));
  wrap.append(el("div", { class: "card" },
    el("p", {}, el("strong", { text: "Username: " }), state.username),
    el("p", {}, el("strong", { text: "Role: " }), state.role)));
  wrap.append(el("div", { class: "card" },
    el("h2", { text: "Sessions" }),
    el("p", { class: "muted", text: "Lost a device, or think someone else signed in? Sign out every other device. This one stays signed in." }),
    el("button", {
      type: "button", class: "danger",
      on: {
        click: async () => {
          try {
            const r = await api("/api/auth/sessions/revoke", { method: "POST" });
            setToken(r.access_token);
            flash("Other devices are signed out.");
          } catch (err) { flash(err.message, true); }
          render();
        },
      },
    }, "Sign out everywhere else")));
  wrap.append(el("p", { class: "muted", text: "Two-factor setup is available in the phone app and the API for now." }));
  return wrap;
}

async function adminView() {
  const wrap = el("div");
  wrap.append(el("h1", { text: "Admin · Users" }));
  const users = await api("/api/admin/users");

  const username = el("input", { placeholder: "username (3+ characters)", maxlength: "64" });
  const password = el("input", { type: "password", placeholder: "password (12+ characters)", autocomplete: "new-password" });
  const role = el("select", {}, ...["analyst", "viewer", "admin"].map((r) => el("option", { value: r, text: r })));
  wrap.append(el("div", { class: "card" }, el("h2", { text: "New account" }),
    el("label", { text: "Username" }), username,
    el("label", { text: "Password" }), password,
    el("label", { text: "Role" }), role,
    el("div", { class: "row" }, el("button", {
      class: "primary", type: "button",
      on: {
        click: async () => {
          try {
            await api("/api/admin/users", { method: "POST", body: { username: username.value.trim(), password: password.value, role: role.value } });
            flash("Account created.");
          } catch (err) { flash(err.message, true); }
          render();
        },
      },
    }, "Create account"))));

  const codeBox = el("div");
  wrap.append(codeBox);

  wrap.append(el("h2", { text: `Accounts (${users.length})` }));
  const table = el("table", {},
    el("thead", {}, el("tr", {}, el("th", { text: "User" }), el("th", { text: "Role" }), el("th", { text: "Active" }), el("th", { text: "Actions" }))));
  const body = el("tbody");
  for (const u of users) {
    const isSelf = u.username === state.username;
    const roleSelect = el("select", {
      disabled: isSelf,
      on: {
        change: async (e) => {
          try { await api(`/api/admin/users/${encodeURIComponent(u.username)}`, { method: "PATCH", body: { role: e.target.value } }); flash(`${u.username} is now ${e.target.value}.`); }
          catch (err) { flash(err.message, true); }
          render();
        },
      },
    }, ...["analyst", "viewer", "admin"].map((r) => el("option", { value: r, text: r, selected: r === u.role })));
    const active = el("input", {
      type: "checkbox", checked: u.is_active, disabled: isSelf,
      on: {
        change: async (e) => {
          try { await api(`/api/admin/users/${encodeURIComponent(u.username)}`, { method: "PATCH", body: { is_active: e.target.checked } }); flash(`${u.username} ${e.target.checked ? "is active" : "is deactivated"}.`); }
          catch (err) { flash(err.message, true); }
          render();
        },
      },
    });
    body.append(el("tr", {},
      el("td", {}, u.username, u.mfa_enabled ? el("span", { class: "muted", text: " · MFA" }) : null),
      el("td", {}, roleSelect),
      el("td", {}, active),
      el("td", {},
        el("div", { class: "row" },
          el("button", {
            type: "button", class: "ghost",
            on: {
              click: async () => {
                try {
                  const r = await api(`/api/admin/users/${encodeURIComponent(u.username)}/reset-code`, { method: "POST" });
                  codeBox.replaceChildren(el("div", { class: "card" },
                    el("strong", { text: `Reset code for ${u.username}` }),
                    el("pre", { text: r.code }),
                    el("p", { class: "muted", text: "Works once, for 15 minutes. Share it privately." })));
                } catch (err) { flash(err.message, true); render(); }
              },
            },
          }, "Reset code"),
          el("button", {
            type: "button", class: "ghost", disabled: isSelf,
            on: {
              click: async () => {
                try { await api(`/api/admin/users/${encodeURIComponent(u.username)}/revoke-sessions`, { method: "POST" }); flash(`${u.username} is signed out everywhere.`); }
                catch (err) { flash(err.message, true); }
                render();
              },
            },
          }, "Sign out everywhere")))));
  }
  table.append(body);
  wrap.append(el("div", { class: "card scroll" }, table));
  wrap.append(el("div", { class: "row" }, el("button", { type: "button", on: { click: () => downloadCsv("audit") } }, "Download audit log CSV")));
  return wrap;
}

// ---------- shell ----------

const TABS = [
  { id: "home", label: "Home", view: homeView, need: "viewer" },
  { id: "alerts", label: "Alerts & news", view: alertsView, need: "viewer" },
  { id: "documents", label: "Documents", view: documentsView, need: "viewer" },
  { id: "vault", label: "Vault", view: vaultView, need: "viewer" },
  { id: "account", label: "Account", view: accountView, need: "viewer" },
  { id: "admin", label: "Admin", view: adminView, need: "admin" },
];

function renderNav() {
  const nav = document.getElementById("nav");
  nav.replaceChildren();
  for (const t of TABS) {
    if (!atLeast(t.need)) continue;
    nav.append(el("button", {
      type: "button", class: "ghost tabbtn",
      "aria-current": state.tab === t.id ? "page" : null,
      on: { click: () => { state.tab = t.id; render(); } },
    }, t.label));
  }
  nav.hidden = false;
}

async function render() {
  const app = document.getElementById("app");
  const signedIn = Boolean(getToken());
  document.getElementById("btn-logout").hidden = !signedIn;
  document.getElementById("nav").hidden = !signedIn;

  if (!signedIn && state.tab !== "reset") state.tab = "login";
  if (!signedIn && state.tab === "reset") { app.replaceChildren(resetView()); return; }
  if (!signedIn) {
    app.replaceChildren(flashNode() || document.createTextNode(""), loginView());
    return;
  }
  if (!state.role) {
    try { await loadMe(); } catch (_) { setToken(null); return render(); }
  }
  renderNav();
  const current = TABS.find((t) => t.id === state.tab) || TABS[0];
  if (!atLeast(current.need)) state.tab = "home";
  const target = TABS.find((t) => t.id === state.tab);
  const notice = flashNode();
  app.replaceChildren(...(notice ? [notice] : []), loading(4));
  try {
    const content = await target.view();
    if (state.tab === target.id) app.replaceChildren(...(notice ? [notice] : []), content);
  } catch (err) {
    app.replaceChildren(...(notice ? [notice] : []), el("div", { class: "flash bad", role: "alert", text: err.message }));
  }
}

// ---------- start ----------

document.getElementById("btn-theme").addEventListener("click", () => {
  applyTheme(currentTheme() === "dark" ? "light" : "dark");
});

document.getElementById("btn-logout").addEventListener("click", () => {
  setToken(null);
  state.username = null;
  state.role = null;
  state.tab = "login";
  flash("Signed out.");
  render();
});

(function start() {
  let saved = null;
  try { saved = localStorage.getItem(THEME_KEY); } catch (_) { /* optional */ }
  applyTheme(saved === "light" ? "light" : "dark");
  render();
})();
