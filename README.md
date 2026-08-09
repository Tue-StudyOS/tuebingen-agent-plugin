# Tuebingen Agent Plugin

An independent, open-source Agent Plugin for anonymous campus discovery and opt-in, read-only University of Tuebingen Alma workflows in compatible ChatGPT, Codex, and MCP clients.

> [!IMPORTANT]
> This community project is not an official service of the University of Tuebingen. University and service names identify interoperable systems; they do not imply endorsement.

## Status

v0.1 is implemented and tested as a hosted-ready service. The public deployment is not live until the Tue-StudyOS operators configure Auth0 and Fly.io secrets. End users will not install Python, clone a wrapper, or create an `.env` file.

The implementation provides:

- six anonymous public tools for modules, lectures, events, canteens, study-space occupancy, and TIMMS recordings;
- eight OAuth-scoped Alma tools for connection status, profile, timetable, progress, exams, enrolments, report listing, and explicit PDF retrieval;
- a separate CSRF-protected browser form for Alma linking and disconnecting;
- eight-hour in-memory Alma cookie sessions with no password persistence;
- a Streamable HTTP MCP endpoint, plugin manifest, workflow skills, container, Fly.io configuration, and CI.

Read the [design specification](docs/superpowers/specs/2026-08-09-tuebingen-agent-plugin-design.md) for the trust and product boundaries.

## Privacy model

The agent never receives Alma credentials. When personal data is requested, `alma_connection_status` returns a short-lived browser link. The hosted connection page sends credentials over TLS directly to the service, authenticates a new wrapper `AlmaClient`, validates the account, discards the submitted password, and keeps only the resulting cookie session in memory.

Restart, deployment, disconnect, upstream expiry, or the eight-hour limit requires relinking. There is no local `.env` discovery, credential fallback, persistent database, or shared private-data cache.

## Tool surface

| Anonymous | Linked Alma (`alma:read`) |
| --- | --- |
| `public_search_modules` | `alma_connection_status` |
| `public_current_lectures` | `alma_profile` |
| `public_events` | `alma_timetable` |
| `public_canteens` | `alma_academic_progress` |
| `public_seat_availability` | `alma_exams` |
| `public_timms_search` | `alma_enrolments` |
|  | `alma_list_documents` |
|  | `alma_get_document` |

`alma_academic_progress` counts only numeric credits whose Alma exam record has an explicit passed status. It returns the evidence used and never infers pass state or grade from a course title, enrolment, or timetable.

## Local operator development

End users do not perform these steps. Contributors and deployment operators can run:

```bash
uv sync --python 3.13 --extra dev
uv run pytest
uv run tuebingen-plugin
```

Copy the variable names from `.env.example` into the process environment; the application deliberately does not load dotenv files. `AUTH0_ISSUER` must be the exact HTTPS issuer, `AUTH0_AUDIENCE` the MCP resource URL, and the Auth0 API must grant `alma:read`.

The production endpoints are:

- `POST /mcp` — Streamable HTTP MCP
- `GET /.well-known/oauth-protected-resource/mcp` — OAuth resource metadata
- `GET|POST /connect/alma` — one-time Alma connection flow
- `GET|POST /disconnect/alma` — one-time disconnect flow
- `GET /healthz` — dependency-free readiness

## Deploying to Fly.io

The included `fly.toml` targets one shared CPU in Frankfurt with 512 MB and keeps one machine running because sessions are process-local. Before the first deploy:

```bash
fly apps create tuebingen-agent-plugin
fly secrets set \
  AUTH0_ISSUER=https://YOUR_TENANT.eu.auth0.com/ \
  AUTH0_JWKS_URL=https://YOUR_TENANT.eu.auth0.com/.well-known/jwks.json
fly deploy
```

Configure the Auth0 resource server audience as `https://tuebingen-agent-plugin.fly.dev/mcp`, enable RS256, register the compatible agent clients and callbacks, and grant the `alma:read` scope. Store `FLY_API_TOKEN` as a GitHub Actions secret to use the manual deployment workflow.

Cloudflare is optional later for DNS, WAF, and edge rate limiting; it is not required to run the application.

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

v0.1 is read-only. It does not include ILIAS, Moodle, mail, custom in-chat UI, persistent sessions, professor roster/grading tools, registrations, submissions, or messages. See the design specification for the staged roadmap.

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [PRIVACY.md](PRIVACY.md) before contributing or operating the service.

## License

Apache-2.0. See [LICENSE](LICENSE).
