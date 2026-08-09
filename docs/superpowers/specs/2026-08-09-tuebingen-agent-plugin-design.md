# Tuebingen Agent Plugin v0.1 design

Status: approved in conversation; awaiting review of this written specification.

## Product definition

The Tuebingen Agent Plugin is an independent, open-source plugin for public and
authenticated University of Tuebingen workflows. One install works across
compatible ChatGPT and Codex surfaces without requiring a local repository,
Python environment, wrapper installation, or environment file.

The first release proves one complete private vertical slice: a user links an
Alma account through a hosted, non-model-controlled login page and receives
read-only academic information through a remote MCP server. Public information
works without an account.

This is a community project, not an official University of Tuebingen service.
The UI, README, and publication metadata must not imply endorsement.

## Users and goals

- Students can inspect schedules, earned credits, examinations, enrolments, and
  official documents without copying private portal data into chat.
- Teaching staff and researchers can use public discovery and any Alma data
  their own connected account is authorized to expose. v0.1 does not claim
  specialized professor, roster, grading, or administrative workflows.
- People without university accounts can use campus and course discovery.

## v0.1 scope

### Anonymous public tools

| Tool | Purpose | Main output |
| --- | --- | --- |
| `public_search_modules` | Search the module catalogue | Title, identifier, credits, term metadata, source |
| `public_current_lectures` | Find lectures on a date | Title, time, room, organizer, source |
| `public_events` | Search campus events | Title, time, location, URL |
| `public_canteens` | Read canteen menus | Venue, date, dishes, labels, prices when published |
| `public_seat_availability` | Inspect published study-space occupancy | Location, free/total seats, retrieval time |
| `public_timms_search` | Search public recordings | Title, series, contributors, recording URL |

Public tools declare `noauth`, expose only already-public information, and do
not inspect local files or credential sources.

### Authenticated Alma tools

| Tool | Purpose | Main output |
| --- | --- | --- |
| `alma_connection_status` | Explain whether Alma is usable | State, expiry, relink URL when required |
| `alma_profile` | Identify the active Alma role | Display name and raw role identifiers |
| `alma_timetable` | Read a personal timetable | Course, date/time, room, term |
| `alma_academic_progress` | Summarize earned academic credit | Earned credits and evidence records |
| `alma_exams` | Read examination results | Exam, credits, grade, explicit pass state, term |
| `alma_enrolments` | Read course and exam registrations | Item, kind, status, dates, term |
| `alma_list_documents` | List available official reports | Document ID, kind, label, generated date |
| `alma_get_document` | Fetch one explicitly selected report | PDF resource and metadata |

Alma tools declare OAuth scopes and are unavailable until the Alma connector is
linked. They never accept a username or password as a tool argument.

## Academic information semantics

- `earned_credits` includes only records for which Alma explicitly reports a
  passing result. Enrolled and planned credits are separate fields.
- A grade, pass state, registration state, or credit value is never inferred
  from a course title, timetable presence, or prior conversation.
- Every response includes its source service, retrieval time, and relevant term.
- Derived summaries include the evidence records used in the calculation.
- Unknown account-role identifiers remain raw strings instead of being coerced
  into a guessed student/professor taxonomy.
- PDF contents are fetched only after an explicit document request and are not
  included automatically in briefs or progress summaries.

## Architecture

```text
Agent client
  |-- anonymous MCP call ------------------------------|
  |-- OAuth 2.1 bearer token --------------------------|
                                                        v
                                          Hosted Python MCP service
                                            |-- public clients
                                            |-- Alma session registry
                                            |-- tue-api-wrapper clients
                                                        |
                                                        v
                                           University public/Alma servers

Browser -> StudyOS authorization/connection page -> hosted Python service
```

The repository contains the distributable plugin, workflow skills, hosted MCP
application, tests, deployment configuration, and operating documentation. The
service depends on a pinned, released `tue-api-wrapper` build rather than an
editable sibling checkout. A release must not depend on an unpinned branch.

The MCP endpoint uses Streamable HTTP. Public and authenticated tools share one
endpoint but advertise per-tool `noauth` or OAuth security schemes.

## Authentication and Alma connection

1. The MCP client follows OAuth 2.1 with PKCE through Auth0, configured as the
   established identity provider for the first deployment. Auth0 must publish
   the metadata and client-registration behavior required by the MCP
   authorization contract.
2. The resulting OAuth subject identifies a plugin user; it is not a university
   credential and does not itself grant Alma access.
3. When Alma is unlinked, the server returns a typed `connection_required`
   response with a secure StudyOS connection URL.
4. The connection page, outside model-controlled UI, submits Alma credentials
   over TLS directly to the hosted service.
5. The service authenticates to Alma, retains only the resulting cookie/session
   jar, and discards the submitted password immediately.
6. The session registry maps an opaque OAuth subject to an Alma session. Entries
   expire after eight hours or earlier when Alma expires the upstream session.
7. Process restart or deployment invalidates all v0.1 Alma sessions. Users link
   again; no persistence fallback or hidden credential discovery exists.

The OAuth access token never embeds Alma credentials, cookies, portal HTML, or
documents. Missing, stale, or invalid sessions fail closed.

## Privacy and security boundary

- Passwords, cookies, OAuth tokens, raw portal HTML, signed document URLs, and
  document contents are excluded from logs, traces, analytics, and exceptions.
- Logs contain tool name, duration, outcome code, and a rotating pseudonymous
  user identifier only.
- The server validates issuer, audience, expiry, and required scopes on every
  authenticated request.
- The connection form is protected by CSRF controls, strict origin checks,
  secure cookies, TLS, rate limiting, and generic authentication errors.
- Private tool results are returned only to the authenticated caller and are
  never cached in shared application caches.
- Disconnect and account deletion remove the in-memory Alma session immediately.
- No repository fixture, issue, CI artifact, or example contains real private
  university data.

## Error contract

Expected failures use stable codes and actionable, non-secret messages:

- `connection_required`: open the supplied connection URL.
- `session_expired`: link Alma again.
- `upstream_unavailable`: retry later; no substitute data is returned.
- `not_authorized`: the connected account cannot access the requested record.
- `document_not_found`: refresh the document list before choosing again.
- `invalid_request`: correct the named input field.

The plugin must not fall back to local SDK calls, environment files, cached
conversation claims, or fabricated records after an error.

## Response and UI strategy

v0.1 prioritizes portable structured MCP results and concise model-readable
text. It does not ship a custom in-chat dashboard. The separate connection page
provides only connection status, Alma link/relink, expiry, and disconnect.

This keeps ChatGPT, Codex, and mobile behavior aligned. Custom MCP UI resources
can be added after the data contracts and hosted authentication have survived
real testing.

## Repository shape

```text
.codex-plugin/plugin.json
.mcp.json
skills/
src/tuebingen_plugin/
  app.py
  auth/
  tools/
  sessions/
tests/
docs/
Dockerfile
fly.toml
pyproject.toml
```

Modules stay below the repository's 300-line soft limit. Public tools, Alma
tools, OAuth validation, connection handling, session storage, and response
schemas remain independently testable units.

## Deployment and operations

- Initial target: one Fly.io shared-CPU Machine in Frankfurt with 512 MB memory.
- Keep one Machine running in the test deployment so in-memory sessions are not
  lost merely because traffic is idle; deployments still clear sessions.
- No database or persistent volume is required for v0.1.
- Deployment-only Auth0, signing, and service configuration is injected through
  Fly.io secrets. This operator configuration is not end-user setup and is never
  included in the plugin package.
- GitHub Actions runs tests, plugin validation, dependency auditing, image build,
  and deployment from protected `main` after repository secrets are configured.
- `/healthz` verifies process readiness without contacting or authenticating to
  university services.
- Cloudflare DNS, proxying, rate limiting, and WAF are optional hardening after
  the direct deployment works; Cloudflare is not a second application runtime.

The 512 MB target is an acceptance target, not an assumption: a smoke/load test
must confirm startup and representative requests stay within it before deploy.

## Verification

### Automated

- Plugin manifest and every bundled skill validate with official tooling.
- Public tool contract tests require no environment credentials.
- Each Alma tool rejects absent, invalid, wrong-audience, and expired tokens.
- Connector-isolation tests prove public calls cannot load Alma sessions.
- Academic-progress tests distinguish earned, enrolled, and planned credits.
- Pass and grade tests reject ambiguous or absent upstream evidence.
- Session tests cover creation, expiry, disconnect, and restart invalidation.
- Redaction tests ensure secrets and private payloads never enter logs.
- Sanitized parser fixtures cover expected Alma HTML/report variants.
- Container health, MCP initialization, and a representative tool call pass.

### Manual release gate

- Connect a dedicated test account through the browser flow.
- Use the installed plugin in a fresh ChatGPT/Codex task with no local wrapper.
- Verify public tools, Alma profile, timetable, progress, examinations,
  enrolments, document listing, one explicit PDF fetch, expiry, and disconnect.
- Confirm ILIAS, Moodle, mail, and write tools are absent.
- Inspect logs and artifacts for credential or private-data leakage.

## Open-source project files

The first implementation includes a complete README, Apache-2.0 license,
contribution guide, security policy, privacy/data-flow documentation, issue and
pull-request templates, changelog, code owners, and automated CI. The README
states the unofficial-project boundary and separates implemented capabilities
from the roadmap.

## Deferred roadmap

1. Encrypted persistent upstream sessions with explicit opt-in, revocation,
   retention policy, key rotation, and migration tests.
2. Independently linked read-only ILIAS and Moodle connectors.
3. Independently linked university mail with narrow scopes and no default inbox
   access.
4. Portable MCP UI resources for academic overview and connection status.
5. Account-authorized teaching workflows after separate permission research.
6. Confirmation-gated registrations, submissions, messages, and other writes.

## Acceptance criteria

v0.1 is complete only when:

- A new user can install the plugin and use all public tools without setup.
- A user can link Alma without placing credentials in an agent conversation.
- The authenticated read-only tool set matches this specification.
- Restart, expiry, and disconnect require relinking and reveal no stale data.
- No local repository, executable, Python environment, or `.env` is required.
- All automated checks and the manual release gate pass.
- Public documentation accurately distinguishes shipped and deferred features.
