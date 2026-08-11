from __future__ import annotations

import json
import shutil
import subprocess

from tuebingen_plugin.ui import widget_html


def test_academic_progress_prioritizes_verified_credits_and_explains_ambiguity() -> None:
    payload = {
        "source_service": "alma",
        "retrieved_at": "2026-08-10T21:24:00Z",
        "data": {
            "earned_credits": None,
            "verified_passed_credits": 0,
            "enrolled_credits": None,
            "planned_credits": None,
            "derived_from": "alma_exam_overview",
            "evidence": [],
            "records": [
                {
                    "title": "Zählkonto M.Sc. Informatik / Computer Science",
                    "status": "PV",
                    "cp": "9.0",
                    "grade": "1.86",
                }
            ],
        },
    }

    rendered = _render_text(payload)

    assert "Academic progress" in rendered
    assert "0 verified ECTS" in rendered
    assert "No exam record is explicitly marked as passed." in rendered
    assert "Zählkonto M.Sc. Informatik / Computer Science" in rendered
    assert "9 ECTS" in rendered
    assert "Grade 1.86" in rendered
    assert "Status PV" in rendered
    assert "PV is not explicit pass evidence" in rendered
    assert "Alma" in rendered
    assert "Updated Aug 10, 2026" in rendered
    assert "Earned Credits" not in rendered
    assert "Enrolled Credits" not in rendered
    assert "Planned Credits" not in rendered
    assert "Derived From" not in rendered
    assert "alma_exam_overview" not in rendered
    assert "2026-08-10T21:24:00Z" not in rendered


def test_academic_progress_discloses_additional_records_without_nested_scroll() -> None:
    payload = {
        "source_service": "alma",
        "data": {
            "verified_passed_credits": 24,
            "evidence": [{"title": f"Module {number}"} for number in range(4)],
            "records": [
                {"title": f"Module {number}", "status": "Passed", "cp": "6"}
                for number in range(4)
            ],
        },
    }
    tail = """
const nodes = node => [node, ...node.children.flatMap(nodes)];
const all = nodes(rootElement);
const button = all.find(node => node.className === "secondary");
const list = all.find(node => node.className === "records");
const items = [...list.children];
const before = items.map(item => Boolean(item.hidden));
list.children = Object.assign({length: items.length}, items);
button.onclick();
const after = items.map(item => Boolean(item.hidden));
console.log(JSON.stringify({label: button.textContent, before, after}));
"""

    rendered = json.loads(_run_widget(payload, tail))

    assert rendered == {
        "label": "Show less",
        "before": [False, False, False, True],
        "after": [False, False, False, False],
    }


def _render_text(payload: dict[str, object]) -> str:
    tail = """
const collectText = node => [node.textContent, ...node.children.map(collectText)]
  .filter(Boolean).join(" ");
console.log(collectText(rootElement));
"""
    return _run_widget(payload, tail)


def _run_widget(payload: dict[str, object], tail: str) -> str:
    script = widget_html().split('<script type="module">', 1)[1].split("</script>", 1)[0]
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
"""
    node = shutil.which("node")
    assert node is not None
    result = subprocess.run(  # noqa: S603 - executes the repository's own widget
        [node, "-"],
        input=f"{harness}\n{script}\n{tail}",
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()
