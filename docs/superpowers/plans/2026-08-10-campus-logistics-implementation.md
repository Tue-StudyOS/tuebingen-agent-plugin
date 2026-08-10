# Campus Logistics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add six bounded, source-backed campus logistics tools and dedicated inline cards for Mensa, buildings, public rooms, and room availability.

**Architecture:** Keep wrapper calls thin and lossless while extracting shared public-client plumbing into one focused module. Register the six new contracts in a separate campus module, attach a dedicated MCP App resource, and keep booking submission absent until the wrapper has a verified mutation contract.

**Tech Stack:** Python 3.11-3.13, MCP 2.0, `tue-api-wrapper` 0.3.0, Pydantic, pytest/pytest-asyncio, embedded MCP Apps HTML/CSS/JavaScript, Hatch/uv, Docker.

## Global Constraints

- Version 0.5 remains anonymous and read-only; no booking submission, Anny bearer-token input, member-only claims, or fallback data.
- Preserve source service, retrieval time, and unfamiliar serialized upstream fields.
- Keep source and test files below the 300-line soft limit by responsibility.
- Every production behavior begins with a failing test that fails for the missing behavior.
- Inputs are bounded: building limits 1-100, Anny pages start at 1, page sizes are 1-100, and dates use `YYYY-MM-DD` strings passed to the wrapper.
- A later booking commit is app-only and human-triggered, but no submit tool or stub is included in this release.

---

### Task 1: Extract Shared Public Client Plumbing

**Files:**
- Create: `src/tuebingen_plugin/public_client.py`
- Modify: `src/tuebingen_plugin/public_tools.py`
- Modify: `src/tuebingen_plugin/server.py`
- Test: `tests/test_public_tools.py`

**Interfaces:**
- Produces: `PublicClient`, `PublicClientFactory`, `public_call`, `NOAUTH`, `READ_ONLY`, and `Limit`.
- Consumes: `TuebingenPublicClient` and existing MCP tool handlers.
- [ ] **Step 1: Add a failing compatibility test**

Update `tests/test_public_tools.py` to import `PublicClientFactory` from
`tuebingen_plugin.public_client`. Make the fake TIMMS facade expose the real SDK method names
`item` and `tree`, then assert all eight existing tools retain their envelopes.
- [ ] **Step 2: Run the focused test and verify RED**

Run: `uv run pytest tests/test_public_tools.py -q`

Expected: collection fails because `public_client` is missing; after only that import exists,
the TIMMS detail calls fail because production incorrectly calls `fetch_item`/`fetch_tree`.
- [ ] **Step 3: Extract the shared definitions**

Create `public_client.py` with the existing protocols plus Anny and campus-detail methods:

```python
PublicClientFactory = Callable[[], PublicClient]


async def public_call(
    factory: PublicClientFactory,
    operation: Callable[[PublicClient], object],
) -> object:
    client = factory()
    return await anyio.to_thread.run_sync(partial(operation, client))
```

Move `NOAUTH`, `READ_ONLY`, and `Limit` there. Update registrations and `server.py` imports.
Align TIMMS calls with the actual SDK facade: `client.timms.item(...)` and
`client.timms.tree(...)`. Tool names and result shapes stay unchanged.
- [ ] **Step 4: Run the focused test and verify GREEN**

Run: `uv run pytest tests/test_public_tools.py tests/test_server.py -q`

Expected: all existing public and server tests pass.
- [ ] **Step 5: Commit the refactor**

```bash
git add src/tuebingen_plugin/public_client.py src/tuebingen_plugin/public_tools.py \
  src/tuebingen_plugin/server.py tests/test_public_tools.py
git commit -m "fix(public): align and share client plumbing"
```

### Task 2: Add Campus Logistics Tool Contracts

**Files:**
- Create: `src/tuebingen_plugin/campus_tools.py`
- Create: `tests/test_campus_tools.py`
- Modify: `src/tuebingen_plugin/public_tools.py`
- Modify: `src/tuebingen_plugin/public_client.py`
- Modify: `tests/test_server.py`

**Interfaces:**
- Produces: `CAMPUS_TOOL_NAMES` and `register_campus_tools`.
- Consumes: `PublicClientFactory`, shared metadata/types, and `response_envelope`.
- [ ] **Step 1: Write failing registration and forwarding tests**

Create fake campus and Anny facades and tests for these exact calls:

```python
await server.call_tool("public_canteen", {"canteen_id": 611, "menu_date": "2026-08-10"})
await server.call_tool(
    "public_buildings", {"query": "morgen", "area": "Karte A", "limit": 5}
)
await server.call_tool("public_building", {"path": "/universitaet/.../morgenstelle-16/"})
await server.call_tool(
    "public_room_resources", {"query": "cube", "page": 1, "page_size": 10}
)
await server.call_tool("public_room_resource", {"slug": "cube-ammerbau"})
await server.call_tool(
    "public_room_availability",
    {"resource_id": "112141", "service_id": "7880", "date": "2026-08-11"},
)
```

Assert anonymous read-only annotations, source envelopes, exact forwarding, and bounded building
filtering that preserves serialized records and area links.
- [ ] **Step 2: Run the new test and verify RED**

Run: `uv run pytest tests/test_campus_tools.py -q`

Expected: collection fails because `campus_tools` is missing.
- [ ] **Step 3: Implement the six minimal handlers**

Use one helper for envelope creation and one pure building filter:

```python
def filter_buildings(
    directory: object, *, query: str, area: str, limit: int
) -> dict[str, object]:
    payload = serialize(directory)
    buildings = payload.get("buildings", [])
    # Case-insensitive title/area predicates; preserve matching record dictionaries unchanged.
    return {**payload, "buildings": matches[:limit]}
```

Register the new module from `register_public_tools`. Do not catch and replace upstream errors;
let the MCP server return a real call failure rather than mock data.
- [ ] **Step 4: Run focused tools/server tests and verify GREEN**

Run: `uv run pytest tests/test_campus_tools.py tests/test_public_tools.py tests/test_server.py -q`

Expected: all tests pass and the server lists 32 tools total.
- [ ] **Step 5: Commit the campus tool surface**

```bash
git add src/tuebingen_plugin/campus_tools.py src/tuebingen_plugin/public_client.py \
  src/tuebingen_plugin/public_tools.py tests/test_campus_tools.py tests/test_server.py
git commit -m "feat(campus): add Mensa building and room tools"
```

### Task 3: Add the Campus MCP App

**Files:**
- Create: `src/tuebingen_plugin/campus_ui.py`
- Create: `tests/test_campus_ui.py`
- Modify: `src/tuebingen_plugin/campus_tools.py`
- Modify: `src/tuebingen_plugin/server.py`

**Interfaces:**
- Produces: `CAMPUS_WIDGET_URI`, `campus_widget_html`, and `register_campus_widget`.
- Consumes: tool `structuredContent`, MCP Apps tool-result notifications, and vetted links.
- [ ] **Step 1: Write failing widget contract tests**

Assert that the resource uses `text/html;profile=mcp-app`, the six tools reference
`CAMPUS_WIDGET_URI`, and the HTML contains domain renderers for:

```text
canteen_id, menus, address_lines, latitude, longitude,
bookings_enabled, services, available, remaining_number_available
```

Also assert recursive safe formatting exists and the literal rendering path never calls
`String(value)` for an object, preventing `[object Object]` in nested arrays.
- [ ] **Step 2: Run the widget tests and verify RED**

Run: `uv run pytest tests/test_campus_ui.py -q`

Expected: collection fails because `campus_ui` is missing.
- [ ] **Step 3: Implement the dedicated widget and metadata**

Create a focused HTML resource with:

- Mensa header/address/map action and menu cards;
- building title/address/map label/coordinate cards;
- room resource cards with properties/services;
- availability rows with local times and explicit availability labels;
- empty and error states;
- `window.openai.openExternal({href})` with portable bridge navigation where supported;
- `textContent`-only rendering for upstream text.

Register the resource once from `server.py`. Attach `meta={"ui": {"resourceUri": CAMPUS_WIDGET_URI}, ...}`
to each campus tool.
- [ ] **Step 4: Run UI and tool tests and verify GREEN**

Run: `uv run pytest tests/test_campus_ui.py tests/test_campus_tools.py tests/test_ui_widget.py -q`

Expected: all widget and existing student-widget tests pass.
- [ ] **Step 5: Commit the widget**

```bash
git add src/tuebingen_plugin/campus_ui.py src/tuebingen_plugin/campus_tools.py \
  src/tuebingen_plugin/server.py tests/test_campus_ui.py
git commit -m "feat(ui): render campus logistics cards"
```

### Task 4: Release Metadata, Skills, and Documentation

**Files:**
- Modify: `.codex-plugin/plugin.json`
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Modify: `src/tuebingen_plugin/__init__.py`
- Modify: `README.md`
- Modify: `CHANGELOG.md`
- Modify: `PRIVACY.md`
- Modify: `skills/tuebingen-campus-discovery/SKILL.md`
- Modify: `tests/test_plugin_package.py`

**Interfaces:**
- Produces: version `0.5.0` and routing guidance for the six tools.
- Consumes: final tool names and approved exclusions.
- [ ] **Step 1: Write failing package assertions**

Change package tests to expect version `0.5.0`, the unchanged four-skill count, and campus skill
text containing all six new tool names.
- [ ] **Step 2: Run package tests and verify RED**

Run: `uv run pytest tests/test_plugin_package.py -q`

Expected: version and skill-surface assertions fail against `0.4.0`.
- [ ] **Step 3: Update release surfaces**

Bump all four version locations to `0.5.0`, regenerate `uv.lock`, document the new tools and
anonymous boundary, and state plainly that member-only rooms and booking submission are not in
this release.
- [ ] **Step 4: Run package and skill validation and verify GREEN**

Run:

```bash
uv run pytest tests/test_plugin_package.py -q
for skill_dir in skills/*; do
  uv run python /Users/sebastianboehler/.codex/skills/.system/skill-creator/scripts/quick_validate.py "$skill_dir"
done
```

Expected: package tests and all four skill validations pass.
- [ ] **Step 5: Commit the release metadata**

```bash
git add .codex-plugin/plugin.json pyproject.toml uv.lock src/tuebingen_plugin/__init__.py \
  README.md CHANGELOG.md PRIVACY.md skills/tuebingen-campus-discovery/SKILL.md \
  tests/test_plugin_package.py
git commit -m "docs: release campus logistics v0.5"
```

### Task 5: Verify, Push, and Refresh the Local Plugin

**Files:**
- Modify mechanically: `/Users/sebastianboehler/plugins/tuebingen-agent-plugin-dev/`

**Interfaces:**
- Produces: synchronized `origin/main`, green CI, live catalog, and refreshed plugin cache.
- Consumes: committed source and the existing ngrok endpoint.
- [ ] **Step 1: Run the complete local verification gate**

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -q
uv build
uv run pip-audit
uv run python /Users/sebastianboehler/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
git diff --check
docker build -t tuebingen-agent-plugin:0.5.0 .
```

Expected: all commands pass; the audit may skip only the unpublished root project itself.
- [ ] **Step 2: Smoke-test the container and live public methods**

Verify `/healthz`, OAuth metadata, `tools/list`, one current Mensa detail, the building directory,
and public room resources. Do not claim member-only availability or booking.
- [ ] **Step 3: Push and verify the remote commit**

```bash
git push origin main
test "$(git rev-parse HEAD)" = "$(git ls-remote origin refs/heads/main | cut -f1)"
```
- [ ] **Step 4: Watch GitHub Actions to success**

Use `gh run list --branch main --commit "$(git rev-parse HEAD)"`, then
`gh run watch <run-id> --exit-status`.
- [ ] **Step 5: Refresh the development plugin and backend**

Synchronize the four skills and updated dev manifest metadata, run
`update_plugin_cachebuster.py`, validate the local bundle, reinstall
`tuebingen-agent-plugin-dev@personal`, restart the backend on port 18083 with the existing ngrok
public URL, and verify the live catalog contains all 32 tools.
- [ ] **Step 6: Report the exact completion boundary**

Report commits, pushed SHA, CI URL, local plugin version, live public results, and the explicit
absence of booking submission/member-room claims.
