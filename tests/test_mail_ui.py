from __future__ import annotations

import json
import shutil
import subprocess

from tuebingen_plugin.ui import widget_html


def test_widget_labels_mail_as_private_read_only_plain_text() -> None:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
    payload = {
        "source_service": "mail",
        "data": {
            "mailbox": "INBOX",
            "uid": "42",
            "subject": "Research colloquium",
            "from_name": "Ada Lovelace",
            "is_unread": True,
            "body_text": "Plain-text details.",
            "attachment_names": ["agenda.pdf"],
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
    assert "University Mail · read-only" in rendered
    assert "Private message data" in rendered
    assert "Research colloquium" in rendered
    assert "Plain-text details." in rendered
    assert "agenda.pdf" in rendered
    assert "[object Object]" not in rendered
