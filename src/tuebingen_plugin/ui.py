# ruff: noqa: E501 - embedded HTML, CSS, and JavaScript retain readable source lines
from typing import Any

from mcp.server import MCPServer

from tuebingen_plugin.config import Settings
from tuebingen_plugin.ui_academic import ACADEMIC_PROGRESS_SCRIPT

WIDGET_URI = "ui://tuebingen/student-data-v1.html"
WIDGET_MIME_TYPE = "text/html;profile=mcp-app"


def widget_html() -> str:
    return _WIDGET_HTML.replace("__ACADEMIC_PROGRESS_SCRIPT__", ACADEMIC_PROGRESS_SCRIPT)


def register_student_data_widget(server: MCPServer[Any], settings: Settings) -> None:
    origin = str(settings.public_base_url).rstrip("/")

    @server.resource(
        WIDGET_URI,
        name="tuebingen-student-data",
        title="Uni Tuebingen StudyOS student data",
        description="Account connection, study data, and official documents.",
        mime_type=WIDGET_MIME_TYPE,
        meta={
            "ui": {
                "prefersBorder": True,
                "csp": {"connectDomains": [origin], "resourceDomains": []},
            },
            "openai/widgetDescription": (
                "Unofficial Uni Tuebingen StudyOS account, study data, and document view."
            ),
            "openai/widgetPrefersBorder": True,
            "openai/widgetCSP": {
                "connect_domains": [origin],
                "resource_domains": [],
            },
        },
    )
    def student_data_widget() -> str:
        return widget_html()


_WIDGET_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Uni Tuebingen StudyOS</title>
  <style>
    :root { color-scheme: light dark; font: 14px/1.45 system-ui, sans-serif; }
    body { margin: 0; color: CanvasText; background: Canvas; }
    main { padding: 14px 16px 12px; }
    h1 { margin: 0; font-size: 17px; letter-spacing: -.01em; }
    h2 { margin: 16px 0 6px; font-size: 13px; }
    p { margin: 5px 0 11px; }
    .muted { color: color-mix(in srgb, CanvasText 65%, transparent); }
    .status { display: flex; align-items: center; gap: 8px; }
    .dot { width: 9px; height: 9px; border-radius: 50%; background: #9ca3af; }
    .ok .dot { background: #16a34a; }
    .error { color: #b91c1c; }
    .metric { margin: 13px 0 12px; }
    .metric strong { font-size: 27px; font-weight: 650; letter-spacing: -.025em; }
    .summary { padding: 9px 10px; border-radius: 9px; background: color-mix(in srgb, CanvasText 6%, Canvas); }
    .records { display: grid; gap: 7px; }
    .record { padding: 9px 0; border-top: 1px solid color-mix(in srgb, CanvasText 12%, transparent); }
    .record:first-child { border-top: 0; }
    .record-title { font-weight: 600; }
    .metadata { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 3px; font-size: 13px; }
    .detail { display: grid; grid-template-columns: minmax(100px,.5fr) 1fr; gap: 4px 12px; padding: 4px 0; }
    label { display: grid; gap: 4px; margin: 10px 0; }
    input, button { box-sizing: border-box; min-height: 38px; border-radius: 8px; font: inherit; }
    input { width: 100%; padding: 7px 9px; border: 1px solid color-mix(in srgb, CanvasText 24%, transparent); background: Canvas; color: CanvasText; }
    button { padding: 7px 12px; border: 0; color: white; background: #155e75; cursor: pointer; transition: transform 120ms ease-out, opacity 120ms ease-out; }
    button.secondary { min-height: 32px; padding: 5px 0; color: CanvasText; background: transparent; }
    button:active { transform: scale(.96); }
    button:disabled { cursor: wait; opacity: .65; }
    .badge { display: inline-block; padding: 2px 7px; border-radius: 999px; background: color-mix(in srgb, #16a34a 18%, Canvas); }
    .source { margin-top: 14px; padding-top: 8px; border-top: 1px solid color-mix(in srgb, CanvasText 12%, transparent); }
    ul { padding-left: 20px; }
  </style>
</head>
<body><main><div id="app" aria-live="polite"><p class="muted">Loading…</p></div></main>
<script type="module">
  const app = document.getElementById("app");
  let latestOutput = window.openai?.toolOutput;
  let latestMetadata = window.openai?.toolResponseMetadata;
  const pending = new Map();
  let nextId = 1;

  const element = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };

  const replace = (...nodes) => app.replaceChildren(...nodes);
  const friendly = (key) => key.replaceAll("_", " ").replace(/\b\w/g, c => c.toUpperCase());
  const display = value => value === null || value === undefined || value === "" ? "—" : String(value);
  const errorMessage = output => {
    if (typeof output.error === "string") return output.error_description ?? output.error;
    if (output.error && typeof output.error === "object") {
      return output.error.message ?? output.error.description ?? output.error.code ?? "Request failed.";
    }
    return output.error_description ?? "Request failed.";
  };

  function resultMeta(metadata) {
    return metadata?.mcp_tool_result?._meta
      ?? metadata?.call_tool_result?._meta
      ?? metadata?._meta
      ?? {};
  }

  function request(method, params) {
    const id = nextId++;
    window.parent.postMessage({jsonrpc: "2.0", id, method, params}, "*");
    return new Promise((resolve, reject) => pending.set(id, {resolve, reject}));
  }

  function notify(method, params = {}) {
    window.parent.postMessage({jsonrpc: "2.0", method, params}, "*");
  }

  async function callTool(name, args = {}) {
    if (window.openai?.callTool) return window.openai.callTool(name, args);
    return request("tools/call", {name, arguments: args});
  }

  function renderConnection(output, meta) {
    const connected = Boolean(output.connected);
    const status = element("div", undefined, `status ${connected ? "ok" : ""}`);
    status.append(element("span", undefined, "dot"), element("strong", connected ? "Alma connected" : "Connect Alma"));
    const description = element("p", connected
      ? "Your authenticated Alma session is ready for read-only tools."
      : "Enter credentials here. They go directly to the connector and never through chat.", "muted");
    replace(status, description);
    const handoff = resultMeta(meta)["tuebingen/connection"];
    if (!handoff) return;
    if (connected) {
      const button = element("button", "Disconnect Alma");
      button.onclick = () => submitConnection(handoff, {}, button);
      app.append(button);
      return;
    }
    const form = document.createElement("form");
    const username = document.createElement("input");
    username.name = "username"; username.autocomplete = "username"; username.required = true;
    const password = document.createElement("input");
    password.name = "password"; password.type = "password"; password.autocomplete = "current-password"; password.required = true;
    const userLabel = element("label", "University username"); userLabel.append(username);
    const passLabel = element("label", "Password"); passLabel.append(password);
    const button = element("button", "Connect securely"); button.type = "submit";
    const message = element("p", "", "muted");
    form.append(userLabel, passLabel, button, message);
    form.onsubmit = async event => {
      event.preventDefault();
      message.textContent = "Connecting…";
      const ok = await submitConnection(handoff, {username: username.value, password: password.value}, button);
      password.value = "";
      message.textContent = ok ? "Connected." : "Connection failed. Check your credentials and try again.";
    };
    app.append(form);
  }

  async function submitConnection(handoff, credentials, button) {
    button.disabled = true;
    try {
      const body = new URLSearchParams({...handoff, ...credentials});
      const response = await fetch(handoff.action_url, {
        method: "POST", credentials: "omit",
        headers: {"Content-Type": "application/x-www-form-urlencoded"}, body,
      });
      if (!response.ok) return false;
      const refreshed = await callTool("alma_connection_status");
      render(refreshed?.structuredContent ?? refreshed?.structured_content, refreshed);
      return true;
    } catch (_) {
      return false;
    } finally {
      button.disabled = false;
    }
  }

  function renderObject(data, omitted = []) {
    const scalar = Object.entries(data).filter(([key, value]) =>
      !omitted.includes(key) && value !== null && value !== undefined && typeof value !== "object");
    const nested = Object.entries(data).filter(([, value]) => value && typeof value === "object");
    const nodes = [];
    if (scalar.length) {
      const details = element("div");
      for (const [key, value] of scalar) {
        const row = element("div", undefined, "detail");
        row.append(element("span", friendly(key), "muted"));
        row.append(key === "status" ? element("span", display(value), "badge") : element("span", display(value)));
        details.append(row);
      }
      nodes.push(details);
    }
    for (const [key, value] of nested) {
      nodes.push(element("h2", friendly(key)), renderValue(value));
    }
    return nodes.length ? nodes : [element("p", "No data available.", "muted")];
  }

  function renderArray(rows) {
    if (!rows.length) return element("p", "No records found.", "muted");
    if (!rows.every(row => row && typeof row === "object" && !Array.isArray(row))) {
      const list = document.createElement("ul");
      rows.forEach(value => list.append(element("li", display(value))));
      return list;
    }
    const list = element("div", undefined, "records");
    for (const row of rows) {
      const record = element("article", undefined, "record");
      const title = row.title ?? row.name ?? row.subject;
      if (title) record.append(element("div", title, "record-title"));
      record.append(...renderObject(row, title ? ["title", "name", "subject"] : []));
      list.append(record);
    }
    return list;
  }

__ACADEMIC_PROGRESS_SCRIPT__

  function renderValue(value) {
    if (Array.isArray(value)) return renderArray(value);
    const section = document.createElement("section");
    if (value && typeof value === "object") section.append(...renderObject(value));
    else section.append(element("p", display(value)));
    return section;
  }

  function renderScopedData(data, service) {
    const mail = service === "mail";
    const section = element("section", undefined, "stack");
    section.append(
      element("h2", mail ? "University Mail · read-only" : "PPI exam protocols · read-only"),
      element("p", mail ? "Private message data is shown only for this requested tool result. Messages cannot be sent or moved." : "PPI uses a separate password. Token counts are informational; borrowing and token requests are unavailable.", "muted"),
    );
    section.append(...(data && typeof data === "object" && !Array.isArray(data) ? renderObject(data) : [renderValue(data)]));
    return section;
  }

  function render(output = latestOutput, metadata = latestMetadata) {
    latestOutput = output; latestMetadata = metadata;
    if (!output) return replace(element("p", "No data returned.", "muted"));
    if (output.error) return replace(element("p", errorMessage(output), "error"));
    if (Object.hasOwn(output, "connected")) return renderConnection(output, metadata);
    const data = output.data ?? output;
    if (data && typeof data === "object" && Object.hasOwn(data, "verified_passed_credits")) renderAcademicProgress(data);
    else if (["mail", "ppi"].includes(output.source_service)) replace(renderScopedData(data, output.source_service));
    else replace(...(data && typeof data === "object" && !Array.isArray(data) ? renderObject(data) : [renderValue(data)]));
    if (output.source_service || output.retrieved_at) {
      const footer = element("p", undefined, "muted source");
      if (output.source_service) footer.append(element("span", friendly(output.source_service)));
      if (output.retrieved_at) {
        const date = new Date(output.retrieved_at);
        const updated = Number.isNaN(date.valueOf()) ? output.retrieved_at : new Intl.DateTimeFormat("en-US", {
          month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
        }).format(date);
        footer.append(element("span", ` · Updated ${updated}`));
      }
      app.append(footer);
    }
  }

  window.addEventListener("message", event => {
    if (event.source !== window.parent || event.data?.jsonrpc !== "2.0") return;
    const message = event.data;
    if (message.id !== undefined && pending.has(message.id)) {
      const waiter = pending.get(message.id); pending.delete(message.id);
      message.error ? waiter.reject(message.error) : waiter.resolve(message.result); return;
    }
    if (message.method === "ui/notifications/tool-result") {
      render(message.params?.structuredContent, message.params);
    }
  }, {passive: true});

  async function initialize() {
    if (window.openai) {
      render();
      return;
    }
    try {
      await request("ui/initialize", {
        appCapabilities: {availableDisplayModes: ["inline"]},
        appInfo: {name: "tuebingen-student-data", version: "1.0.0"},
        protocolVersion: "2026-01-26",
      });
      notify("ui/notifications/initialized");
    } catch (_) {
      replace(element("p", "The host could not initialize this component.", "error"));
    }
  }
  initialize();
</script></body></html>"""
