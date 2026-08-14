# ruff: noqa: E501 - embedded HTML, CSS, and JavaScript retain readable source lines
from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from tuebingen_plugin.config import Settings

CAMPUS_WIDGET_URI = "ui://tuebingen/campus-logistics-v1.html"
CAMPUS_WIDGET_MIME_TYPE = "text/html;profile=mcp-app"
CAMPUS_UI_META = {
    "ui": {"resourceUri": CAMPUS_WIDGET_URI},
    "openai/outputTemplate": CAMPUS_WIDGET_URI,
}


def campus_widget_html() -> str:
    return _CAMPUS_WIDGET_HTML


def register_campus_widget(server: MCPServer[Any], settings: Settings) -> None:
    del settings

    @server.resource(
        CAMPUS_WIDGET_URI,
        name="tuebingen-campus-logistics",
        title="Uni Tuebingen StudyOS campus logistics",
        description="Campus services, course discovery, and Tuebingen Talks.",
        mime_type=CAMPUS_WIDGET_MIME_TYPE,
        meta={
            "ui": {
                "prefersBorder": True,
                "csp": {"connectDomains": [], "resourceDomains": []},
            },
            "openai/widgetDescription": (
                "Unofficial Uni Tuebingen StudyOS campus, course, and Talks information."
            ),
            "openai/widgetPrefersBorder": True,
            "openai/widgetCSP": {
                "connect_domains": [],
                "resource_domains": [],
            },
        },
    )
    def campus_widget() -> str:
        return campus_widget_html()


_CAMPUS_WIDGET_HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Campus logistics</title>
  <style>
    :root { color-scheme: light dark; font: 14px/1.45 system-ui, sans-serif; }
    body { margin: 0; color: CanvasText; background: Canvas; }
    main { padding: 16px; }
    h1 { margin: 0 0 4px; font-size: 18px; }
    h2 { margin: 18px 0 8px; font-size: 15px; }
    h3 { margin: 0 0 8px; font-size: 14px; }
    p { margin: 5px 0; }
    .muted { color: color-mix(in srgb, CanvasText 62%, transparent); }
    .error { color: #b91c1c; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit,minmax(180px,1fr)); gap: 9px; }
    .card { border: 1px solid color-mix(in srgb, CanvasText 16%, transparent); border-radius: 10px; padding: 11px; }
    .talk-card { border: 1px solid color-mix(in srgb, #a51e37 45%, transparent); border-radius: 12px; padding: 13px; }
    .field { display: grid; grid-template-columns: minmax(80px,.6fr) minmax(100px,1.4fr); gap: 8px; padding: 4px 0; }
    .field > span:first-child { color: color-mix(in srgb, CanvasText 62%, transparent); }
    .stack { display: grid; gap: 7px; }
    .timeline { display: grid; gap: 9px; border-left: 2px solid color-mix(in srgb, CanvasText 18%, transparent); padding-left: 12px; }
    .tag { display: inline-block; margin: 2px 4px 2px 0; padding: 2px 7px; border-radius: 999px; background: color-mix(in srgb, CanvasText 9%, transparent); }
    .source { margin-top: 14px; padding-top: 8px; border-top: 1px solid color-mix(in srgb, CanvasText 12%, transparent); }
    progress { width: 100%; accent-color: #a51e37; }
    a { color: LinkText; overflow-wrap: anywhere; }
  </style>
</head>
<body><main><h1>Campus logistics</h1><div id="app" aria-live="polite"><p class="muted">Loading…</p></div></main>
<script type="module">
  const app = document.getElementById("app");
  let latestOutput = window.openai?.toolOutput;
  const pending = new Map();
  let nextId = 1;

  const primitive = value => value === null || ["string", "number", "boolean"].includes(typeof value);
  const friendly = key => key.replaceAll("_", " ").replace(/\b\w/g, letter => letter.toUpperCase());
  const text = value => value === null || value === undefined || value === "" ? "—" : `${value}`;
  const element = (tag, value, className) => {
    const node = document.createElement(tag);
    if (value !== undefined) node.textContent = text(value);
    if (className) node.className = className;
    return node;
  };
  const replace = (...nodes) => app.replaceChildren(...nodes);

  function link(url, label = url) {
    const node = element("a", label);
    node.href = url;
    node.onclick = event => {
      if (!window.openai?.openExternal) return;
      event.preventDefault();
      window.openai.openExternal({href: url});
    };
    return node;
  }

  function linkLabel(url) {
    if (url.startsWith("https://alma.uni-tuebingen.de/")) return "Open in Alma";
    if (url.startsWith("https://ovidius.uni-tuebingen.de/")) return "Open in ILIAS";
    if (url.startsWith("https://moodle.zdv.uni-tuebingen.de/")) return "Open in Moodle";
    return "Open link";
  }

  function scalarRow(key, value) {
    const row = element("div", undefined, "field");
    let rendered;
    if (key === "occupancy_percent" && Number.isFinite(Number(value))) {
      rendered = element("div");
      const gauge = document.createElement("progress");
      gauge.max = 100; gauge.value = Number(value);
      rendered.append(element("span", `${value}%`), gauge);
    } else {
      rendered = typeof value === "string" && /^https:\/\//.test(value)
        ? link(value, linkLabel(value))
        : element("span", text(value));
    }
    row.append(element("span", friendly(key)), rendered);
    return row;
  }

  function renderObject(record, compact = false) {
    const section = element("section", undefined, compact ? "card" : "stack");
    const entries = Object.entries(record);
    const headingKey = entries.find(([key, value]) => ["title", "name", "label"].includes(key) && primitive(value));
    if (headingKey && compact) section.append(element("h3", headingKey[1]));
    for (const [key, value] of entries) {
      if (compact && headingKey?.[0] === key) continue;
      if (primitive(value)) {
        section.append(scalarRow(key, value));
        continue;
      }
      const group = element("div", undefined, "stack");
      group.append(element("strong", friendly(key)));
      group.append(renderValue(value, true));
      section.append(group);
    }
    return section;
  }

  function renderArray(values) {
    if (!values.length) return element("p", "No records found.", "muted");
    if (values.every(primitive)) {
      const tags = element("div");
      values.forEach(value => tags.append(element("span", text(value), "tag")));
      return tags;
    }
    const timed = values.every(value => value && typeof value === "object" && !Array.isArray(value)
      && ["timestamp", "starts_at", "start_date", "date_time"].some(key => value[key]));
    if (timed) {
      const timeline = element("div", undefined, "timeline");
      values.forEach(value => timeline.append(renderObject(value, true)));
      return timeline;
    }
    const grid = element("div", undefined, "grid");
    values.forEach(value => grid.append(
      value && typeof value === "object" && !Array.isArray(value)
        ? renderObject(value, true)
        : renderValue(value, true)
    ));
    return grid;
  }

  function renderTalk(record) {
    const card = element("article", undefined, "talk-card");
    card.append(element("h3", record.title || "Untitled talk"));
    const fields = [
      ["speaker", record.speaker_name],
      ["host", record.host ?? record.host_name ?? record.organizer],
      ["time", record.timestamp],
      ["location", record.location],
    ];
    const series = record.series ?? record.tags?.map(tag => tag?.name).filter(Boolean).join(", ");
    fields.push(["series", series]);
    fields.forEach(([key, value]) => { if (value) card.append(scalarRow(key, value)); });
    card.append(scalarRow("abstract", record.description || "No abstract published."));
    if (typeof record.source_url === "string" && /^https:\/\//.test(record.source_url)) {
      const row = element("div", undefined, "field");
      row.append(element("span", "Official link"), link(record.source_url, "Official talk page"));
      card.append(row);
    }
    return card;
  }

  function renderTalks(data) {
    const items = Array.isArray(data) ? data : Array.isArray(data?.items) ? data.items : [data];
    if (!items.length) return element("p", "No talks found.", "muted");
    const container = element("div", undefined, "stack");
    if (!Array.isArray(data) && data?.scope) {
      const count = Number.isFinite(Number(data.total_hits)) ? ` · ${data.total_hits} result(s)` : "";
      container.append(element("p", `${friendly(data.scope)} talks${count}`, "muted"));
    }
    const grid = element("div", undefined, "grid");
    items.forEach(item => grid.append(renderTalk(item)));
    container.append(grid);
    return container;
  }

  function renderValue(value, compact = false) {
    if (Array.isArray(value)) return renderArray(value);
    if (value && typeof value === "object") return renderObject(value, compact);
    return element("span", text(value));
  }

  function errorMessage(output) {
    if (typeof output.error === "string") return output.error_description ?? output.error;
    return output.error?.message ?? output.error?.description ?? output.error?.code ?? "Request failed.";
  }

  function render(output = latestOutput) {
    latestOutput = output;
    if (!output) return replace(element("p", "No campus data returned.", "muted"));
    if (output.error) return replace(element("p", errorMessage(output), "error"));
    const data = output.data ?? output;
    replace(output.source_service === "talks_public" ? renderTalks(data) : renderValue(data));
    if (output.source_service || output.retrieved_at) {
      const footer = element("p", undefined, "muted source");
      if (output.source_service) footer.append(element("span", friendly(output.source_service)));
      if (output.retrieved_at) footer.append(element("span", ` · ${output.retrieved_at}`));
      app.append(footer);
    }
  }

  function request(method, params) {
    const id = nextId++;
    window.parent.postMessage({jsonrpc: "2.0", id, method, params}, "*");
    return new Promise((resolve, reject) => pending.set(id, {resolve, reject}));
  }

  window.addEventListener("message", event => {
    if (event.source !== window.parent || event.data?.jsonrpc !== "2.0") return;
    const message = event.data;
    if (message.id !== undefined && pending.has(message.id)) {
      const waiter = pending.get(message.id); pending.delete(message.id);
      message.error ? waiter.reject(message.error) : waiter.resolve(message.result); return;
    }
    if (message.method === "ui/notifications/tool-result") {
      render(message.params?.structuredContent);
    }
  }, {passive: true});

  async function initialize() {
    if (window.openai) return render();
    try {
      await request("ui/initialize", {
        appCapabilities: {availableDisplayModes: ["inline"]},
        appInfo: {name: "tuebingen-campus-logistics", version: "1.0.0"},
        protocolVersion: "2026-01-26",
      });
      window.parent.postMessage({jsonrpc: "2.0", method: "ui/notifications/initialized", params: {}}, "*");
    } catch (_) {
      replace(element("p", "The host could not initialize this component.", "error"));
    }
  }
  initialize();
</script></body></html>"""
