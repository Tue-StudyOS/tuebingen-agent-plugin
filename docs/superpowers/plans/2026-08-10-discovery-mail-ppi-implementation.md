# Discovery, Mail, PPI, and Talks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship plugin v0.7.0 with source-scoped course discovery, dedicated Tuebingen Talks presentation, independently opt-in University Mail, and separately authenticated read-only PPI protocols.

**Architecture:** Extend and release `tue-api-wrapper` 0.4.0 with injectable, non-persistent discovery dependencies and restorable PPI cookie sessions. In the plugin, keep one tool set and OAuth scope per private service, normalize discovery at the wrapper boundary, use transient IMAP sessions for Mail, and use encrypted cookie persistence for PPI. Keep Talks public and separate from courses.

**Tech Stack:** Python 3.11-3.13, MCP 2.0, Starlette, OAuth 2.1 with PKCE, requests, IMAP, encrypted SQLite session storage, pytest, unittest, Ruff, mypy, uv, Docker.

## Global Constraints

- Public course discovery and Tuebingen Talks require no account.
- `alma:read`, `ilias:read`, `moodle:read`, `mail:read`, and `ppi:read` are independent scopes and sessions.
- PPI credentials use a separate form section and password from University services.
- Never persist passwords, bearer tokens, Mail contents, or private discovery documents.
- Do not expose enrolment, registration, borrowing, token requests, message moves, or subscription writes.
- Raw authenticated HTML, action URLs, cookies, CSRF/session keys, form payloads, and signed URLs are never model-visible.
- All source and test files remain at or below the repository's 300-line soft limit.
- Existing unrelated changes in the wrapper checkout remain untouched; wrapper release work uses an isolated worktree from `main`.

---

### Task 1: Releaseable wrapper discovery and PPI session contract

**Files:**
- Modify in wrapper worktree: `package/src/tue_api_wrapper/course_discovery_service.py`
- Modify in wrapper worktree: `package/src/tue_api_wrapper/ppi_client.py`
- Modify in wrapper worktree: `package/pyproject.toml`
- Modify in wrapper worktree: `package/tests/test_course_discovery.py`
- Modify in wrapper worktree: `package/tests/test_ppi_client.py`

**Interfaces:**
- Produces: `CourseDiscoveryService(..., moodle_loader: Callable[[], MoodleClient] | None = None, persist_cache: bool = True)`.
- Produces: `PpiClient.restore_authenticated_session() -> None` for encrypted-cookie restoration.
- Produces: published `tue-api-wrapper==0.4.0`.

- [ ] **Step 1: Create an isolated wrapper worktree from exact `origin/main`**

Run the `superpowers:using-git-worktrees` workflow so the dirty primary wrapper checkout is not modified. Fetch and require the worktree commit to equal remote `main` at `ce64a52c958851fe36d40a68468b328e44a8785a` before editing.

- [ ] **Step 2: Write failing wrapper tests**

Add tests proving an injected Moodle loader is used, `persist_cache=False` neither loads nor saves the shared cache, and a restored PPI client can execute an authenticated GET using an encrypted-restored cookie jar.

```python
service = CourseDiscoveryService(
    public_alma=public_alma,
    moodle_loader=lambda: moodle,
    persist_cache=False,
)
result = service.search("robotics", include_private=True)
self.assertIn("moodle", {item.document.source for item in result.results})
self.assertFalse(cache_path.exists())

client = PpiClient(base_url="https://ppi.example", session=session)
client.restore_authenticated_session()
self.assertEqual(client.fetch_lecture_catalog().lectures[0].title, "Machine Learning")
```

- [ ] **Step 3: Verify RED**

Run: `python -m unittest package.tests.test_course_discovery package.tests.test_ppi_client -v`

Expected: failures for the unknown `moodle_loader`, `persist_cache`, and `restore_authenticated_session` interfaces.

- [ ] **Step 4: Implement the minimal wrapper changes**

Store the optional Moodle loader, skip `CourseDiscoveryCache.load/save` when persistence is disabled, and use the injected loader instead of `build_moodle_client`. Add a documented PPI restoration method that marks only an encrypted-cookie-restored instance as eligible for server-side authentication validation on its next request.

- [ ] **Step 5: Verify GREEN and full wrapper package**

Run:

```bash
python -m unittest package.tests.test_course_discovery package.tests.test_ppi_client -v
python -m unittest discover -s package/tests -v
python -m build package
```

Expected: all commands exit 0 and both wheel and source distribution report version `0.4.0`.

- [ ] **Step 6: Commit, push, release, and verify PyPI**

Commit `feat(package): support isolated discovery sessions`, then `chore(release): publish wrapper 0.4.0`. Push `main`, wait for CI, publish GitHub release `python-v0.4.0`, wait for the trusted-publishing workflow, and verify `https://pypi.org/pypi/tue-api-wrapper/0.4.0/json` returns 200.

### Task 2: Generalize connector sessions and OAuth credential groups

**Files:**
- Modify: `src/tuebingen_plugin/oauth_provider.py`
- Modify: `src/tuebingen_plugin/oauth_routes.py`
- Modify: `src/tuebingen_plugin/service_login.py`
- Modify: `src/tuebingen_plugin/sessions.py`
- Modify: `src/tuebingen_plugin/server.py`
- Test: `tests/test_learning_oauth.py`
- Create: `tests/test_service_scope_isolation.py`
- Modify: `tests/test_sessions.py`

**Interfaces:**
- Produces: scopes `mail:read` and `ppi:read`.
- Produces: `OAuthServiceConnector.credential_group: Literal["university", "ppi"]`.
- Produces: session restoration hook `restore_authenticated_session()` when present.
- Produces: closing through `client.close()` before falling back to `client.session.close()`.

- [ ] **Step 1: Write failing scope and credential-group tests**

```python
assert set(SUPPORTED_SCOPES) == {
    "alma:read",
    "ilias:read",
    "moodle:read",
    "mail:read",
    "ppi:read",
}
assert "University password" in university_form
assert "Separate PPI password" in ppi_form
assert 'name="ppi_password"' in mixed_form
assert mail_sessions.status(subject)["connected"] is True
assert alma_sessions.status(subject) == {"connected": False}
```

Also test mixed University/PPI usernames must normalize to the same ZDV identifier, failed authentication closes all newly created clients, and revoking one scope leaves other sessions intact.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest -q tests/test_learning_oauth.py tests/test_service_scope_isolation.py tests/test_sessions.py`

Expected: failures because the scopes and credential groups do not exist.

- [ ] **Step 3: Implement connector grouping and lifecycle**

Extend `OAuthServiceConnector` with `credential_group`. Render only required form sections, map credentials by group, compare mixed identities before authentication, delete password values in `finally`, and preserve transactional cleanup. Generalize close and restoration hooks without adding credential persistence.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest -q tests/test_learning_oauth.py tests/test_service_scope_isolation.py tests/test_sessions.py`

Expected: all tests pass.

- [ ] **Step 5: Commit**

Commit: `feat(auth): isolate mail and ppi service consent`.

### Task 3: Source-scoped course discovery

**Files:**
- Create: `src/tuebingen_plugin/discovery_tools.py`
- Create: `src/tuebingen_plugin/discovery_projection.py`
- Modify: `src/tuebingen_plugin/public_tools.py`
- Modify: `src/tuebingen_plugin/server.py`
- Create: `tests/test_discovery_tools.py`
- Modify: `tests/test_plugin_package.py`

**Interfaces:**
- Produces tools `public_course_discovery`, `alma_course_discovery`, `ilias_course_discovery`, and `moodle_course_discovery`.
- Produces `safe_discovery_result(value: object) -> dict[str, object]`.

- [ ] **Step 1: Write failing tool tests**

Register the four tools with synthetic clients and assert exact security metadata: public uses `noauth`; private tools use only their matching existing scope. Assert all results share `source`, `kind`, `title`, `url`, `module_code`, `term`, `instructors`, `tags`, `score`, and `match_reason`, and private records are never written to a cache path.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest -q tests/test_discovery_tools.py`

Expected: import or missing-tool failures.

- [ ] **Step 3: Implement bounded per-source discovery**

Use wrapper `CourseDiscoveryService(..., persist_cache=False)` per call with only the requested source loader. Keep limits at 1-50, validate returned URLs with existing origin guards, project results through `safe_discovery_result`, and use the campus UI template. Do not add a model-callable refresh tool.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest -q tests/test_discovery_tools.py tests/test_extended_public_tools.py tests/test_learning_tools.py`

Expected: all tests pass.

- [ ] **Step 5: Commit**

Commit: `feat(discovery): add source-scoped course search`.

### Task 4: Dedicated Tuebingen Talks UI

**Files:**
- Modify: `src/tuebingen_plugin/campus_ui.py`
- Modify: `src/tuebingen_plugin/public_catalog_tools.py`
- Modify: `tests/test_campus_ui.py`
- Modify: `tests/test_extended_public_tools.py`

**Interfaces:**
- Consumes existing `public_talks` and `public_talk` tools.
- Produces talk cards with title, speaker, host, time, location, series, abstract state, and official link.

- [ ] **Step 1: Write a failing real-shaped Talks rendering test**

Pass structured talk search and detail records into the widget harness and assert the rendered text contains speaker, series, time, and location while excluding `[object Object]`.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest -q tests/test_campus_ui.py -k talk`

Expected: missing talk-specific fields or card semantics.

- [ ] **Step 3: Add talk-specific rendering without merging course discovery**

Detect `talks_public` output, prioritize talk fields, and preserve the existing public tool names and no-auth metadata.

- [ ] **Step 4: Verify GREEN and commit**

Run: `uv run pytest -q tests/test_campus_ui.py tests/test_extended_public_tools.py`

Commit: `feat(ui): emphasize public Tuebingen talks`.

### Task 5: Independently opt-in University Mail

**Files:**
- Create: `src/tuebingen_plugin/mail_tools.py`
- Create: `src/tuebingen_plugin/mail_projection.py`
- Modify: `src/tuebingen_plugin/server.py`
- Modify: `src/tuebingen_plugin/ui.py`
- Create: `tests/test_mail_tools.py`
- Create: `tests/test_mail_oauth.py`
- Modify: `tests/test_ui_widget.py`

**Interfaces:**
- Produces tools `mail_mailboxes`, `mail_mailbox`, and `mail_message` under `mail:read`.
- Produces `safe_mail_summary` and `safe_mail_message` explicit projections.

- [ ] **Step 1: Write failing Mail contract and privacy tests**

Assert independent OAuth linking, bounded list/query arguments, explicit selected-message retrieval, and projections that contain safe plain text but exclude HTML, remote images, raw headers, cookies, action URLs, and attachment bytes.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest -q tests/test_mail_tools.py tests/test_mail_oauth.py tests/test_ui_widget.py -k mail`

Expected: missing tools, scope, registry, and UI behavior.

- [ ] **Step 3: Implement transient Mail session and tools**

Create a `MailClient` connector with `credential_group="university"`, an in-memory-only registry even when encrypted cookie persistence is configured, and the three read tools. Map Mail login expiry/errors to reconnect challenges and never expose `move_message`.

- [ ] **Step 4: Implement Mail UI projection**

Render privacy-labelled mailbox cards, unread counts, summary rows, and selected plain-text message detail. Bound body text and attachment names in the server projection before UI rendering.

- [ ] **Step 5: Verify GREEN and commit**

Run: `uv run pytest -q tests/test_mail_tools.py tests/test_mail_oauth.py tests/test_ui_widget.py`

Commit: `feat(mail): add independent read-only connector`.

### Task 6: Separately authenticated PPI protocol reads

**Files:**
- Create: `src/tuebingen_plugin/ppi_tools.py`
- Create: `src/tuebingen_plugin/ppi_projection.py`
- Modify: `src/tuebingen_plugin/server.py`
- Modify: `src/tuebingen_plugin/ui.py`
- Create: `tests/test_ppi_tools.py`
- Create: `tests/test_ppi_oauth.py`
- Modify: `tests/test_ui_widget.py`

**Interfaces:**
- Produces tools `ppi_lecture_catalog`, `ppi_borrowed_lectures`, and `ppi_download_lecture` under `ppi:read`.
- Enforces a 20 MiB protocol download ceiling and PPI's observed ZIP archive contract.

- [ ] **Step 1: Write failing PPI auth, projection, and download tests**

Assert the OAuth page uses `ppi_username` and `ppi_password`, never University password copy, and creates only a PPI session. Assert catalogue/borrowed output omits source URLs and mutation flags, and selected downloads return an `EmbeddedResource` only for `application/zip` within 20 MiB.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest -q tests/test_ppi_tools.py tests/test_ppi_oauth.py tests/test_ui_widget.py -k ppi`

Expected: missing PPI scope, tools, and UI.

- [ ] **Step 3: Implement PPI connector and read tools**

Use `PpiClient`, `credential_group="ppi"`, encrypted cookie persistence with the restoration hook, explicit projections, and selected blob download. Map PPI authentication/access errors to connection or upstream errors without exposing messages containing credentials.

- [ ] **Step 4: Implement PPI cards**

Render the dedicated sign-in explanation, token count as informational only, catalogue availability, borrowed-until state, and explicit download metadata. Do not render borrow or token-request controls.

- [ ] **Step 5: Verify GREEN and commit**

Run: `uv run pytest -q tests/test_ppi_tools.py tests/test_ppi_oauth.py tests/test_ui_widget.py`

Commit: `feat(ppi): add separate protocol connector`.

### Task 7: Skills, package contract, privacy, and v0.7.0 release metadata

**Files:**
- Create: `skills/tuebingen-course-discovery/SKILL.md`
- Create: `skills/tuebingen-course-discovery/agents/openai.yaml`
- Create: `skills/tuebingen-mail/SKILL.md`
- Create: `skills/tuebingen-mail/agents/openai.yaml`
- Create: `skills/tuebingen-ppi/SKILL.md`
- Create: `skills/tuebingen-ppi/agents/openai.yaml`
- Modify: `skills/tuebingen-campus-discovery/SKILL.md`
- Modify: `.codex-plugin/plugin.json`
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Modify: `README.md`
- Modify: `PRIVACY.md`
- Modify: `SECURITY.md`
- Modify: `CHANGELOG.md`
- Modify: `tests/test_plugin_package.py`

**Interfaces:**
- Produces plugin/package version `0.7.0` depending on `tue-api-wrapper==0.4.0`.
- Produces exact skill routing for every new tool.

- [ ] **Step 1: Write failing package-contract tests**

Require seven bundled skills, v0.7.0 parity, wrapper 0.4.0, every discovery/mail/PPI tool in exactly one relevant skill, Talks-first routing for research events, and no write method names in skills or production tool constants.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest -q tests/test_plugin_package.py`

Expected: version, skill count, dependency, and routing failures.

- [ ] **Step 3: Update skills and release documentation**

Document independent consent, Mail restart behavior, separate PPI password, public Talks, no private discovery cache, download boundaries, and synthetic-versus-live verification. Bump package and plugin manifests together and regenerate the lockfile.

- [ ] **Step 4: Verify GREEN and commit**

Run:

```bash
uv run pytest -q tests/test_plugin_package.py
for skill in skills/*; do uv run python scripts/validate_skill.py "$skill"; done
```

Commit: `chore(release): prepare plugin v0.7.0`.

### Task 8: Full verification, push, CI, and local development refresh

**Files:**
- Update mechanically: `/Users/sebastianboehler/plugins/tuebingen-agent-plugin-dev/`

**Interfaces:**
- Produces: pushed plugin `main`, green CI, and locally reinstalled cache-busted development plugin.

- [ ] **Step 1: Run the complete local gate**

```bash
git diff --check
uv run python scripts/check_line_count.py
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -q
uv build
uv run pip-audit
docker build -t tuebingen-agent-plugin:test .
uv run python /Users/sebastianboehler/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
for skill in skills/*; do uv run python /Users/sebastianboehler/.codex/skills/.system/skill-creator/scripts/quick_validate.py "$skill"; done
```

Expected: every command exits 0 with no failures or formatting/type errors.

- [ ] **Step 2: Review requirements and commit any final validation-only fixes**

Compare the implementation line-by-line with the approved design, verify no private cache or write tool exists, and commit only necessary final fixes in their logical feature group.

- [ ] **Step 3: Push plugin main and watch CI**

Fetch `origin/main`, require no remote-only commits, push all logical commits, then run `gh run watch <run-id> --exit-status` and require a successful conclusion.

- [ ] **Step 4: Refresh the local development plugin without editing marketplace JSON**

Sync the release skills into the existing local development plugin, preserve its local `.mcp.json`, update its base version to 0.7.0, run `update_plugin_cachebuster.py`, read the personal marketplace name with `read_marketplace_name.py`, and run `codex plugin add tuebingen-agent-plugin-dev@personal`.

- [ ] **Step 5: Report the runtime boundary**

State whether the existing tunneled server was restarted. Do not restart an in-memory authenticated process without explicitly reporting that current upstream sessions will be lost. A new Codex thread is required after reinstall to load the new tool and skill inventory.
