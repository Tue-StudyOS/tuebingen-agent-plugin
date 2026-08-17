# Changelog

## Unreleased

- Replaces the Alma-only bundled authorization request with an explicit five-service consent
  page: Alma, ILIAS, and Moodle are initially selected while Mail and PPI remain separate opt-ins.
- Adds a responsive, keyboard-focusable login and error experience that explains credential use,
  separate PPI authentication, read-only access, and the unofficial project boundary.
- Issues tokens and upstream sessions only for the user-confirmed scope subset, rejects consent
  escalation, and prevents refresh tokens from gaining scopes they did not originally receive.
- Returns private-tool authentication and missing-scope failures at the HTTP transport boundary,
  allowing OAuth clients to launch sign-in or step-up consent without manual plugin reconnection.
- Adds a cross-service daily-brief skill that reuses the existing service-specific routing,
  keeps Mail explicitly opt-in, and excludes document and PPI downloads from background reads.
- Rebrands the public listing as the clearly unofficial Uni Tuebingen StudyOS project with
  original assets and a verified personal publisher identity boundary.
- Adds the OpenAI domain-verification route, corrected read-only tool annotations, submission
  materials, reviewer cases, privacy disclosures, terms, and support documentation.
- Adds a generic single-host Caddy/Compose deployment and a validated endpoint-configuration
  helper while removing the stale Fly.io endpoint from the distributable plugin bundle.
- Runs the production image with a direct non-root entry point so its read-only filesystem
  configuration does not require a writable `uv` cache.

## 0.7.0 - 2026-08-10

- Adds source-scoped course discovery across the public catalogue and separately connected
  Alma, ILIAS, and Moodle services without a shared private index.
- Adds dedicated inline cards for public Tuebingen research talks and source-labelled course
  results.
- Adds independent, read-only University Mail connection and tools while keeping its session
  memory-only even when encrypted persistence is enabled.
- Adds independent PPI sign-in, catalogue and entitlement reads, and explicit bounded ZIP
  retrieval while excluding signup, borrowing, and token requests.
- Separates University and PPI credential groups, requires matching normalized ZDV identities
  for mixed authorization, and revokes each service scope independently.
- Pins the published `tue-api-wrapper` 0.4.0 contracts and adds workflow skills for course
  discovery, Mail, and PPI.

## 0.6.0 - 2026-08-10

- Restricts public building, Alma module-detail, and authenticated ILIAS fetch targets;
  rejects cross-origin ILIAS and Alma redirects.
- Recursively removes connected-service action URLs, credentials, cookies, hidden
  payloads, and session keys from model-visible results.
- Restores OAuth challenges when an upstream service session is missing or expires and
  applies the request-body ceiling to the public MCP endpoint.
- Expands wrapper coverage to 34 anonymous reads, 10 Alma reads, all eight ILIAS reads,
  and all eight Moodle reads without adding writes or booking actions.
- Adds recursive academic cells, pass-status badges, source timestamps, public timelines,
  occupancy gauges, host-portable widget sandboxing, complete workflow-skill routing,
  repository validators, and build gates.

## 0.5.0 - 2026-08-10

- Adds public canteen detail, official building search and detail, study-room discovery,
  room detail, and published availability tools.
- Adds a dedicated inline campus component that safely renders nested menus, addresses,
  room services, and availability without coercing records to object strings.
- Fixes TIMMS detail and tree calls to match the current wrapper facade.
- Keeps campus logistics anonymous and read-only; availability is not presented as a
  reservation, and booking remains excluded pending a verified human-confirmed submit flow.

## 0.4.0 - 2026-08-10

- Preserves ALMA exam records and returns an unknown earned-credit total instead of a
  misleading zero when no explicit passed rows are available.
- Lists and downloads exam reports, including Transcript of Records, through ALMA's
  report-specific workflow.
- Adds independently scoped, read-only ILIAS memberships, tasks, deadlines, and content.
- Adds independently scoped, read-only Moodle dashboard, calendar, courses, grades, and
  notifications.
- Adds public TIMMS recording-detail and collection-browse tools.
- Stores ALMA, ILIAS, and Moodle cookie sessions in isolated encrypted namespaces while
  discarding the submitted university password immediately.

## 0.3.0 - 2026-08-10

- Added an adaptive MCP Apps component for inline Alma linking and common student data.
- Keeps university credential values out of MCP arguments and model-visible results while
  preserving the one-time browser fallback.
- Replaced the external Auth0 dependency with a project-owned OAuth 2.1 authorization-code
  service using PKCE, dynamic client registration, refresh rotation, and revocation.
- Uses the Alma login only to validate the account and establish an encrypted cookie session;
  it creates no separate user profile and immediately discards the password.
- Stores encrypted OAuth metadata and keyed hashes of opaque artifacts in the same optional
  SQLite state database as upstream service sessions.
- Applies host validation and bounded request bodies to all OAuth and credential endpoints.

## 0.2.0 - 2026-08-10

- Added an optional encrypted SQLite store for restart-safe Alma cookie sessions.
- Added keyed subject identifiers, authenticated encryption, tamper detection, and strict key validation.
- Added end-to-end restart coverage through the browser-link and authenticated MCP flows.
- Invalidates a linked session when Alma redirects back to login instead of reporting generic upstream failure.
- Fails the connection flow closed when encrypted session storage is unavailable.

## 0.1.0 - 2026-08-09

- Added six anonymous public University of Tuebingen tools.
- Added eight OAuth-scoped, read-only Alma tools.
- Added browser-mediated Alma linking with CSRF, origin, expiry, and rate-limit controls.
- Added evidence-only earned-credit derivation and explicit PDF retrieval.
- Added plugin skills, CI, container packaging, and Fly.io deployment configuration.
