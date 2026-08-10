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
async def test_alma_widget_uses_host_sandbox_with_scoped_network_access() -> None:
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
            "csp": {
                "connectDomains": ["https://plugin.example"],
                "resourceDomains": [],
            },
        },
        "openai/widgetDescription": (
            "Unofficial Uni Tuebingen StudyOS account, study data, and document view."
        ),
        "openai/widgetPrefersBorder": True,
        "openai/widgetCSP": {
            "connect_domains": ["https://plugin.example"],
            "resource_domains": [],
        },
    }
    assert len(contents) == 1
    assert contents[0].mime_type == "text/html;profile=mcp-app"
    assert "Uni Tuebingen StudyOS" in str(contents[0].content)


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
            "message": "Sign in to use private University services.",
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

    assert result.stdout.strip() == "Sign in to use private University services."


def test_widget_preserves_exam_status_and_recursively_renders_nested_cells() -> None:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    payload = {
        "source_service": "alma",
        "data": {
            "exams": [
                {
                    "level": 1,
                    "kind": "module",
                    "title": "AI for Scientific Discovery",
                    "number": "INF4242",
                    "attempt": 1,
                    "grade": "1.7",
                    "cp": "6.0",
                    "malus": None,
                    "status": "Passed",
                    "release_date": "2026-08-10",
                }
            ],
            "events": [
                {
                    "title": "Machine Learning",
                    "starts_at": "2026-08-10T10:00:00+02:00",
                    "room_details": {"name": "Room A", "building": "Sand 14"},
                }
            ],
        },
    }
    harness = f"""
class Element {{
  constructor(tag) {{
    this.tag = tag; this.children = []; this.textContent = ""; this.className = "";
  }}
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
    result = subprocess.run(  # noqa: S603 - executes the repository's own widget
        [node, "-"],
        input=f"{harness}\n{script}\nconsole.log(collectText(rootElement));",
        text=True,
        capture_output=True,
        check=True,
    )

    rendered = result.stdout.strip()
    assert "Status" in rendered
    assert "Passed" in rendered
    assert "Room A" in rendered
    assert "Sand 14" in rendered
    assert "[object Object]" not in rendered


def test_widget_marks_status_and_shows_source_metadata() -> None:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    payload = {
        "source_service": "alma",
        "retrieved_at": "2026-08-10T11:00:00Z",
        "data": {"exams": [{"title": "Robotics", "status": "Passed"}]},
    }
    harness = f"""
class Element {{
  constructor(tag) {{
    this.tag = tag; this.children = []; this.textContent = ""; this.className = "";
  }}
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
  parent: {{postMessage() {{}}}}, addEventListener() {{}},
}};
const nodes = node => [node, ...node.children.flatMap(nodes)];
"""
    node = shutil.which("node")
    assert node is not None
    result = subprocess.run(  # noqa: S603 - executes the repository's own widget
        [node, "-"],
        input=(
            f"{harness}\n{script}\nconst all=nodes(rootElement);"
            "console.log(JSON.stringify({classes:all.map(n=>n.className),"
            "text:all.map(n=>n.textContent).filter(Boolean).join(' ')}));"
        ),
        text=True,
        capture_output=True,
        check=True,
    )
    rendered = json.loads(result.stdout)

    assert "badge" in rendered["classes"]
    assert "Alma" in rendered["text"]
    assert "2026-08-10T11:00:00Z" in rendered["text"]
