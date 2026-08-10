# Tuebingen Agent Plugin

An independent, open-source Agent Plugin for anonymous campus discovery and opt-in,
read-only University of Tuebingen Alma, ILIAS, and Moodle workflows in compatible
ChatGPT, Codex, and MCP clients.

> [!IMPORTANT]
> This community project is not an official service of the University of Tuebingen. University and service names identify interoperable systems; they do not imply endorsement.

## Status

The current implementation is a hosted-ready, single-container MCP and OAuth service. The public deployment is not live until the Tue-StudyOS operators choose a host and publish the final MCP URL. End users will not install Python, clone a wrapper, provide credentials in chat, create a separate plugin account, or create an `.env` file.

The implementation provides:

- fourteen anonymous public tools for modules, lectures, events, canteens, buildings,
  study-room discovery and availability, occupancy, and TIMMS recordings;
- eight OAuth-scoped Alma tools for connection status, profile, timetable, progress, exams, enrolments, report listing, and explicit PDF retrieval;
- four independently scoped ILIAS tools for memberships, tasks, assignment deadlines,
  and explicitly selected content;
- six independently scoped Moodle tools for the dashboard, calendar, courses, grades,
  and notifications;
- a project-owned OAuth 2.1 authorization-code service with PKCE, dynamic client registration, refresh-token rotation, and revocation;
- adaptive inline MCP Apps components for Alma linking and academic records, plus
  canteen menus, buildings, study rooms, and availability;
- isolated eight-hour upstream cookie sessions with optional encrypted SQLite persistence
  and no password persistence;
- a Streamable HTTP MCP endpoint, plugin manifest, workflow skills, container, Fly.io configuration, and CI.

Read the [design specification](docs/superpowers/specs/2026-08-09-tuebingen-agent-plugin-design.md) for the trust and product boundaries.

## Privacy model

The agent never receives university credentials. During OAuth authorization, the host opens the
plugin's small service login page in its in-app browser. That page sends credentials over TLS
directly to the same hosted service; values never become MCP tool arguments or model-visible
output. The service authenticates only the requested Alma, ILIAS, or Moodle connector,
discards the submitted password, retains only the resulting cookie jar, and redirects to
the agent's registered callback. Each service has a separate OAuth scope and session record.

With persistence configured, cookie jars and OAuth metadata are encrypted with AES-GCM before SQLite storage. Opaque authorization codes and tokens are indexed only by keyed hashes and are never stored in raw form. Restart and deployment restore still-valid authorization and service sessions; disconnect, upstream expiry, the eight-hour limit, corruption, or key rotation fails closed. Without both persistence variables, the deliberately lean in-memory behavior remains. There is no local `.env` discovery, credential fallback, password storage, user-profile database, or shared private-data cache.

## Tool surface

| Anonymous | Alma (`alma:read`) | ILIAS (`ilias:read`) | Moodle (`moodle:read`) |
| --- | --- | --- | --- |
| `public_search_modules` | `alma_connection_status` | `ilias_memberships` | `moodle_dashboard` |
| `public_current_lectures` | `alma_profile` | `ilias_tasks` | `moodle_calendar` |
| `public_events` | `alma_timetable` | `ilias_assignment_deadlines` | `moodle_courses` |
| `public_canteens` | `alma_academic_progress` | `ilias_content` | `moodle_course` |
| `public_canteen` | `alma_exams` |  | `moodle_grades` |
| `public_buildings` | `alma_enrolments` |  | `moodle_notifications` |
| `public_building` | `alma_list_documents` |  |  |
| `public_room_resources` | `alma_get_document` |  |  |
| `public_room_resource` |  |  |  |
| `public_room_availability` |  |  |  |
| `public_seat_availability` |  |  |  |
| `public_timms_search` |  |  |  |
| `public_timms_recording` |  |  |  |
| `public_timms_browse` |  |  |  |

The plugin is intentionally a thin adapter. It returns the wrapper's structured records
with source and retrieval time, preserving unfamiliar upstream fields rather than asking the
plugin to interpret them. It does not expose raw authenticated HTML: portal pages contain
hidden form state, navigation tokens, unrelated personal data, and untrusted markup, and are
too large and unsafe to make model-visible. Small derived views remain evidence-bound.

`alma_academic_progress` counts only numeric credits whose ALMA exam record has an explicit
passed status. If no such rows are present, `earned_credits` is `null`,
`verified_passed_credits` is the sum of the explicit evidence (possibly zero), and the original
records remain available. Aggregate `PV` account rows are preserved but are not relabelled as
passed courses.

## Local operator development

End users do not perform these steps. Contributors and deployment operators can run:

```bash
uv sync --python 3.13 --extra dev
uv run pytest
uv run tuebingen-plugin
```

Copy the variable names from `.env.example` into the process environment; the application deliberately does not load dotenv files. `PUBLIC_BASE_URL` is both the HTTPS OAuth issuer and the base of the MCP resource URL. Configure both `SERVICE_STATE_DATABASE_PATH` and `SERVICE_STATE_ENCRYPTION_KEY`, or neither; partial or malformed persistence configuration stops startup. The previous `ALMA_SESSION_*` variable names remain accepted for v0.2 deployment compatibility.

The production endpoints are:

- `POST /mcp` — Streamable HTTP MCP
- `GET /.well-known/oauth-protected-resource/mcp` — OAuth resource metadata
- `GET /.well-known/oauth-authorization-server` — authorization-server metadata
- `GET|POST /authorize`, `POST /token`, `POST /register`, `POST /revoke` — OAuth endpoints
- `GET|POST /oauth/university` — scope-selected university-service login
- `GET|POST /oauth/alma` — compatibility alias for existing clients
- `GET|POST /connect/alma` — one-time Alma connection flow
- `GET|POST /disconnect/alma` — one-time disconnect flow
- `GET /healthz` — dependency-free readiness

## Hosting requirements

The MCP endpoint and OAuth service run in one small OCI container with one HTTP port and no background worker. Any host is suitable when it provides HTTPS, deployment secrets, outbound access to University services, and roughly 512 MB memory. Encrypted restart-safe state additionally needs a persistent writable POSIX volume. SQLite is intentionally single-instance for this release; do not run multiple replicas against copied or network-shared database files.

Cloudflare can front the service for DNS, WAF, and edge rate limiting. This Python/SQLite release is not a Cloudflare Workers application. A small container host such as Fly.io is the leanest current path.

## Fly.io example

The included `fly.toml` targets one shared CPU in Frankfurt with 512 MB. Before the first deploy:

```bash
fly apps create tuebingen-agent-plugin
fly volumes create plugin_state --region fra --size 1
fly secrets set \
  SERVICE_STATE_ENCRYPTION_KEY=REPLACE_WITH_URLSAFE_BASE64_32_BYTE_KEY
fly deploy
```

Mount the volume at `/data` before using the persistent example. Compatible clients register through the built-in dynamic registration endpoint and request the `alma:read` scope; no external identity tenant, API audience, or user-profile service is required. Store `FLY_API_TOKEN` as a GitHub Actions secret to use the manual deployment workflow.

## Verification

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest
uv run pip-audit
docker build -t tuebingen-agent-plugin:test .
python /path/to/plugin-creator/scripts/validate_plugin.py .
```

The automated suite uses synthetic clients at the upstream boundary. A release still requires a dedicated Alma test account to manually validate live profile, timetable, exam, enrolment, report, expiry, and disconnect behavior.

## Scope and roadmap

The current release is read-only. Its in-chat UI renders public campus logistics and the
existing Alma, ILIAS, and Moodle structured data surfaces. Public room availability is not a
booking. A future booking flow must use a short-lived opaque intent and a widget-only commit
action after explicit human confirmation; it will not be added until the upstream submission
contract is verified. The plugin does not yet include university mail, professor roster or
grading tools, registrations, submissions, or outbound messages. Those higher-risk surfaces
require separate scopes and confirmation policies rather than extending the current read
scopes. See the design specification for the original boundaries and
[secure state notes](docs/session-storage.md) for the backend.

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [PRIVACY.md](PRIVACY.md) before contributing or operating the service.

## License

Apache-2.0. See [LICENSE](LICENSE).
