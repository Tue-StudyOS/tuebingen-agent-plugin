from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

import pytest
from mcp.server import MCPServer

from tuebingen_plugin.config import Settings
from tuebingen_plugin.ui import register_student_data_widget, widget_html


@pytest.mark.asyncio
async def test_alma_widget_resource_is_scoped_to_connector_origin() -> None:
    server = MCPServer("test")
    settings = Settings(
        public_base_url="https://plugin.example",
    )
    register_student_data_widget(server, settings)

    resources = {str(resource.uri): resource for resource in await server.list_resources()}
    widget = resources["ui://tuebingen/student-data-v1.html"]
    contents = await server.read_resource("ui://tuebingen/student-data-v1.html")

    assert widget.mime_type == "text/html;profile=mcp-app"
    assert widget.meta == {
        "ui": {
            "prefersBorder": True,
            "domain": "https://plugin.example",
            "csp": {
                "connectDomains": ["https://plugin.example"],
                "resourceDomains": [],
            },
        },
        "openai/widgetDescription": (
            "University of Tuebingen account, study data, and official documents."
        ),
        "openai/widgetPrefersBorder": True,
        "openai/widgetDomain": "https://plugin.example",
        "openai/widgetCSP": {
            "connect_domains": ["https://plugin.example"],
            "resource_domains": [],
        },
    }
    assert len(contents) == 1
    assert contents[0].mime_type == "text/html;profile=mcp-app"
    assert "University of Tuebingen" in str(contents[0].content)


def test_widget_completes_mcp_apps_handshake_before_rendering() -> None:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    harness = r"""
const messages = [];
let messageHandler;
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.value = ""; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener() {}
}
const rootElement = new Element("div");
globalThis.document = {
  getElementById: () => rootElement,
  createElement: tag => new Element(tag),
};
globalThis.window = {
  openai: undefined,
  parent: {
    postMessage(message) {
      messages.push(message);
      if (message.method === "ui/initialize") {
        queueMicrotask(() => messageHandler({
          source: window.parent,
          data: {jsonrpc: "2.0", id: message.id, result: {
            protocolVersion: "2026-01-26", hostCapabilities: {}
          }},
        }));
      }
    },
  },
  addEventListener(type, handler) { if (type === "message") messageHandler = handler; },
};
"""
    node = shutil.which("node")
    assert node is not None
    program = (
        f"{harness}\n{script}\nsetTimeout(() => console.log(JSON.stringify(messages)), 0);"
    )
    result = subprocess.run(  # noqa: S603 - executes the repository's own widget
        [node, "-"],
        input=program,
        text=True,
        capture_output=True,
        check=True,
    )
    messages: list[dict[str, Any]] = json.loads(result.stdout)

    assert messages[0]["method"] == "ui/initialize"
    assert messages[0]["params"] == {
        "appCapabilities": {"availableDisplayModes": ["inline"]},
        "appInfo": {"name": "tuebingen-student-data", "version": "1.0.0"},
        "protocolVersion": "2026-01-26",
    }
    assert messages[1] == {
        "jsonrpc": "2.0",
        "method": "ui/notifications/initialized",
        "params": {},
    }


def test_widget_renders_structured_oauth_error_message() -> None:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    payload = {
        "ok": False,
        "error": {
            "code": "not_authorized",
            "message": "Sign in to use private Alma tools.",
            "oauth_error": "invalid_token",
        },
    }
    harness = f"""
class Element {{
  constructor(tag) {{ this.tag = tag; this.children = []; this.textContent = ""; }}
  append(...nodes) {{ this.children.push(...nodes); }}
  replaceChildren(...nodes) {{ this.children = nodes; }}
  addEventListener() {{}}
}}
const rootElement = new Element("div");
globalThis.document = {{
  getElementById: () => rootElement,
  createElement: tag => new Element(tag),
}};
globalThis.window = {{
  openai: {{toolOutput: {json.dumps(payload)}, toolResponseMetadata: {{}}}},
  parent: {{postMessage() {{}}}},
  addEventListener() {{}},
}};
const collectText = node => [node.textContent, ...node.children.map(collectText)]
  .filter(Boolean).join(" ");
"""
    node = shutil.which("node")
    assert node is not None
    program = f"{harness}\n{script}\nconsole.log(collectText(rootElement));"
    result = subprocess.run(  # noqa: S603 - executes the repository's own widget
        [node, "-"],
        input=program,
        text=True,
        capture_output=True,
        check=True,
    )

    assert result.stdout.strip() == "Sign in to use private Alma tools."
