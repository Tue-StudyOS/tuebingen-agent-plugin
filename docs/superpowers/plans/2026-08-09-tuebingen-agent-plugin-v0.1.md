# Tuebingen Agent Plugin v0.1 Implementation Plan

> **Required sub-skill:** Use `superpowers:executing-plans` to implement this plan task by task.

**Goal:** Ship and push a hosted-ready, read-only University of Tuebingen Agent Plugin with anonymous public tools and an explicit browser-mediated Alma connection flow.

**Architecture:** A stateless Streamable HTTP MCP endpoint exposes public tools and Auth0-protected Alma tools. A small Starlette browser surface accepts Alma credentials outside agent chat and retains only an authenticated `AlmaClient` session in process memory for eight hours. Public and private adapters both use the released `tue-api-wrapper` package; no local checkout or credential file is consulted.

**Tech stack:** Python 3.13, MCP Python SDK 2.x, Starlette, Auth0/JWT, `tue-api-wrapper` 0.3.0, pytest, Ruff, mypy, Docker, Fly.io.

---

## Task 1: Package, configuration, and plugin scaffold

**Files:**
- Create: `pyproject.toml`, `.python-version`, `.env.example`
- Create: `.codex-plugin/plugin.json`, `.mcp.json`
- Create: `src/tuebingen_plugin/__init__.py`, `src/tuebingen_plugin/config.py`
- Test: `tests/test_config.py`, `tests/test_plugin_package.py`

1. Write failing tests for strict operator configuration, allowed hosts/origins, and plugin bundle structure.
2. Run the narrow tests and confirm they fail because the modules and manifests do not exist.
3. Add the minimal package metadata, production dependency pins, settings model, and plugin manifests.
4. Run the narrow tests, Ruff, and mypy until green.
5. Commit as `feat: scaffold hosted Tuebingen agent plugin`.

## Task 2: Public read-only MCP tools

**Files:**
- Create: `src/tuebingen_plugin/serialization.py`
- Create: `src/tuebingen_plugin/public_tools.py`
- Test: `tests/test_public_tools.py`

1. Write failing contract tests for the six anonymous tools and their `noauth`/read-only metadata.
2. Verify failure before production code.
3. Implement injected `TuebingenPublicClient` calls via worker threads and stable structured envelopes containing source and retrieval time.
4. Prove no public path references credentials, Auth0 subjects, or Alma session storage.
5. Run the focused and full test suites.

## Task 3: Optional Auth0 identity and in-memory Alma sessions

**Files:**
- Create: `src/tuebingen_plugin/auth.py`
- Create: `src/tuebingen_plugin/sessions.py`
- Create: `src/tuebingen_plugin/errors.py`
- Test: `tests/test_auth.py`, `tests/test_sessions.py`

1. Write failing tests for valid tokens plus missing, expired, wrong-issuer, wrong-audience, and insufficient-scope tokens.
2. Write failing tests for session creation, replacement, expiry, disconnect, and process-local invalidation.
3. Implement Auth0 JWKS verification and an optional bearer authentication backend for the shared MCP endpoint.
4. Implement a lock-protected registry that stores only authenticated `AlmaClient` objects and closes replaced/expired sessions.
5. Run focused security-boundary tests and the full suite.

## Task 4: Secure browser Alma connection flow

**Files:**
- Create: `src/tuebingen_plugin/connection_intents.py`
- Create: `src/tuebingen_plugin/connection_routes.py`
- Test: `tests/test_connection_intents.py`, `tests/test_connection_routes.py`

1. Write failing tests for expiring one-time intents, CSRF matching, origin validation, generic login errors, session creation, and disconnect.
2. Implement short-lived signed/opaque intent storage bound to the OAuth subject.
3. Implement minimal no-store HTML routes with secure cookies, CSP/frame protection, rate limiting, and no credential logging.
4. Authenticate with a newly constructed wrapper `AlmaClient`, validate the profile, store only its live cookie session, and discard form credentials.
5. Run focused route tests and scan logs/source for forbidden secret handling.

## Task 5: Authenticated read-only Alma tools

**Files:**
- Create: `src/tuebingen_plugin/progress.py`
- Create: `src/tuebingen_plugin/alma_tools.py`
- Test: `tests/test_progress.py`, `tests/test_alma_tools.py`

1. Write failing tests for connection status, profile, timetable, exams, enrolments, document listing/fetching, and absent/expired sessions.
2. Write failing progress tests proving only explicit passed statuses with numeric credits count; title or timetable presence must never imply pass/grade.
3. Implement OAuth-subject/session resolution and read-only wrapper calls via worker threads.
4. Return typed errors and source/evidence metadata; return explicitly requested PDF bytes as an MCP blob resource without logging contents or signed URLs.
5. Run focused tests and the full suite.

## Task 6: Server composition and operational packaging

**Files:**
- Create: `src/tuebingen_plugin/server.py`, `src/tuebingen_plugin/__main__.py`
- Create: `Dockerfile`, `fly.toml`, `.dockerignore`
- Create: `.github/workflows/ci.yml`
- Test: `tests/test_server.py`

1. Write failing tests for `/healthz`, MCP initialization, anonymous public calls, authenticated tool visibility/behavior, and protected-resource metadata.
2. Compose one Starlette app around an MCPServer with optional authentication context and strict transport security.
3. Add a non-root, health-checked container and Frankfurt Fly configuration targeting 512 MB.
4. Add CI for tests, formatting/lint, typing, plugin validation, secret scanning, and image build.
5. Run the app locally and execute a real MCP initialization plus representative public tool call with upstream networking stubbed only at the test boundary.

## Task 7: Skills and open-source documentation

**Files:**
- Create: `skills/tuebingen-academic-progress/SKILL.md`
- Create: `skills/tuebingen-campus-discovery/SKILL.md`
- Create: `skills/tuebingen-official-documents/SKILL.md`
- Modify: `README.md`
- Create: `CONTRIBUTING.md`, `SECURITY.md`, `PRIVACY.md`, `CHANGELOG.md`
- Create: `.github/CODEOWNERS`, `.github/ISSUE_TEMPLATE/bug_report.yml`, `.github/pull_request_template.md`

1. Write plugin-package tests that require valid skill frontmatter and clear public/private routing instructions.
2. Add concise skills that require plugin tools, explicit evidence, credential-safe relinking, and no inferred grades or credits.
3. Document implemented capabilities, trust boundaries, operator deployment, testing, non-affiliation, and deferred persistence/connectors.
4. Validate the plugin and all skill files with official validators.

## Task 8: Verification and publication

1. Run fresh `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, and `uv run mypy src`.
2. Run official plugin/skill validation and build the Docker image; smoke-check `/healthz` under the 512 MB configuration where tooling permits.
3. Inspect `git diff`, confirm every source file stays below the 300-line soft limit, and scan for credentials, `.env` fallback logic, placeholders, or private fixtures.
4. Commit remaining code/docs in logical conventional-commit groups.
5. Push the implementation branch, fast-forward `main` after all checks pass, push `main`, and verify the GitHub repository and CI state.
6. Report exactly what is implemented, tested, pushed, and what still requires operator-provided Auth0/Fly configuration or a live dedicated Alma test account.
