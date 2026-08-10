from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from mcp.server import MCPServer

from tuebingen_plugin.campus_ui import (
    CAMPUS_WIDGET_URI,
    campus_widget_html,
    register_campus_widget,
)
from tuebingen_plugin.config import Settings


@pytest.mark.asyncio
async def test_campus_widget_resource_is_scoped_to_connector_origin() -> None:
    server = MCPServer("test")
    register_campus_widget(
        server,
        Settings(public_base_url="https://plugin.example"),
    )

    resources = {str(resource.uri): resource for resource in await server.list_resources()}
    widget = resources[CAMPUS_WIDGET_URI]
    contents = await server.read_resource(CAMPUS_WIDGET_URI)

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
            "University of Tuebingen canteen, building, and room information."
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
    assert "Campus logistics" in str(contents[0].content)


def test_campus_widget_renders_nested_records_without_object_coercion() -> None:
    script = (
        campus_widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    )
    payload = {
        "source_service": "campus_public",
        "data": {
            "name": "Mensa Morgenstelle",
            "address": {"street": "Auf der Morgenstelle 26", "city": "Tuebingen"},
            "meals": [
                {
                    "name": "Lentil curry",
                    "prices": {"students": "3.20 EUR", "staff": "5.40 EUR"},
                    "allergens": ["A", "F"],
                }
            ],
        },
    }
    harness = f"""
class Element {{
  constructor(tag) {{
    this.tag = tag; this.children = []; this.textContent = "";
    this.className = ""; this.href = ""; this.onclick = undefined;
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
  openai: {{toolOutput: {json.dumps(payload)}}},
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

    rendered = result.stdout.strip()
    assert "Mensa Morgenstelle" in rendered
    assert "Auf der Morgenstelle 26" in rendered
    assert "Lentil curry" in rendered
    assert "Students 3.20 EUR" in rendered
    assert "Allergens A F" in rendered
    assert "[object Object]" not in rendered


def test_campus_widget_uses_timeline_gauge_and_source_footer() -> None:
    script = (
        campus_widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    )
    payload = {
        "source_service": "campus_public",
        "retrieved_at": "2026-08-10T11:00:00Z",
        "data": {
            "items": [
                {
                    "title": "AI Research Talk",
                    "timestamp": "2026-08-11T16:00:00+02:00",
                    "location": "Kupferbau",
                    "occupancy_percent": 75,
                }
            ]
        },
    }
    harness = f"""
class Element {{
  constructor(tag) {{
    this.tag = tag; this.children = []; this.textContent = ""; this.className = "";
    this.href = ""; this.value = 0; this.max = 0;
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
  openai: {{toolOutput: {json.dumps(payload)}}},
  parent: {{postMessage() {{}}}},
  addEventListener() {{}},
}};
const nodes = node => [node, ...node.children.flatMap(nodes)];
"""
    node = shutil.which("node")
    assert node is not None
    program = f"""{harness}
{script}
const all = nodes(rootElement);
console.log(JSON.stringify({{
  classes: all.map(node => node.className).filter(Boolean),
  progress: all.filter(node => node.tag === "progress").map(node => node.value),
  text: all.map(node => node.textContent).filter(Boolean).join(" "),
}}));
"""
    result = subprocess.run(  # noqa: S603 - executes the repository's own widget
        [node, "-"], input=program, text=True, capture_output=True, check=True
    )
    rendered = json.loads(result.stdout)

    assert "timeline" in rendered["classes"]
    assert rendered["progress"] == [75]
    assert "Campus Public" in rendered["text"]
    assert "2026-08-10T11:00:00Z" in rendered["text"]
