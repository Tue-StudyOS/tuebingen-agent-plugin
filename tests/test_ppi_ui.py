from __future__ import annotations

import json
import shutil
import subprocess

from tuebingen_plugin.ui import widget_html


def test_widget_labels_ppi_tokens_and_borrowed_state_as_read_only() -> None:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    payload = {
        "source_service": "ppi",
        "data": {
            "tokens": 3,
            "lectures": [
                {
                    "id": 17,
                    "title": "Natural Language Processing",
                    "borrowed_until": "2026-08-17",
                    "download_available": True,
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
  parent: {{postMessage() {{}}}}, addEventListener() {{}},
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
    assert "PPI exam protocols · read-only" in rendered
    assert "separate password" in rendered
    assert "Token counts are informational" in rendered
    assert "Natural Language Processing" in rendered
    assert "2026-08-17" in rendered
    assert "[object Object]" not in rendered
