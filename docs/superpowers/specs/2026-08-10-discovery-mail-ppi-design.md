# Course Discovery, Mail, PPI, and Talks Design

Date: 2026-08-10
Status: Approved design checkpoint

## Goal

Extend the read-only University of Tuebingen plugin with course discovery,
University mail, and PPI exam-protocol support while keeping every private service
independently opt-in. Keep the existing Tuebingen Talks API prominent as a public,
dedicated service rather than mixing talks into course results.

## Principles

- Public discovery and Talks require no account.
- Alma, ILIAS, Moodle, Mail, and PPI remain separate OAuth scopes and sessions.
- Connecting one service must not connect or disclose data from another service.
- University credentials and the separate PPI password are accepted only by the
  connector login page, used for immediate validation, and discarded.
- No password, bearer token, raw authenticated HTML, or mail HTML is persisted or
  returned through MCP.
- The new surface is read-only. Enrolment, borrowing, token requests, message moves,
  subscription changes, and registration remain excluded.

## Chosen Architecture

Use source-scoped tools backed by a shared normalized discovery result schema. This
preserves least-privilege OAuth because MCP tool security requirements are static and
cannot safely vary according to a `sources` argument.

Rejected alternatives:

1. A single "connect everything" scope would make Mail and PPI consent too broad.
2. A generic wrapper-method proxy would expose unstable arguments, mutation methods,
   hidden form state, and output models that have not passed security review.
3. A single private discovery tool requiring all private scopes would force users to
   connect services they do not want to use.

## Service and Scope Model

| Service | Scope | Credentials | Persistence |
| --- | --- | --- | --- |
| Public course discovery | none | none | public bounded cache only |
| Tuebingen Talks | none | none | none required |
| Alma discovery | `alma:read` | University | encrypted cookie session |
| ILIAS discovery | `ilias:read` | University | encrypted cookie session |
| Moodle discovery | `moodle:read` | University | encrypted cookie session |
| University Mail | `mail:read` | University | live IMAP session only |
| PPI | `ppi:read` | separate PPI password | encrypted PPI cookie session |

Mail cannot be restart-persistent without retaining a reusable secret because IMAP
does not issue a restorable browser cookie. The service must not store the University
password merely to reconnect. After a process restart or IMAP expiry, Mail returns a
fresh OAuth challenge. This limitation is explicit in the UI and privacy documentation.

## Course Discovery

Add four source-scoped search tools:

- `public_course_discovery` searches public Alma module and course records.
- `alma_course_discovery` searches authenticated Alma offerings.
- `ilias_course_discovery` searches authenticated ILIAS records.
- `moodle_course_discovery` filters the user's enrolled Moodle courses.

All return a normalized structure with source, kind, title, text summary, official URL,
module code, term, instructors, tags, match score, and match reason when present.
Unknown safe fields may be retained under metadata, but credentials, action URLs,
cookies, session keys, form payloads, and signed URLs are stripped.

Private discovery is stateless and bounded per request. It must not use the wrapper's
shared on-disk discovery cache because that could mix private documents from multiple
hosted users. The agent may call more than one source tool only when the user has chosen
those services and the corresponding scopes are available. The skill combines the
normalized results; the server does not silently broaden scope.

Public discovery may cache public documents only. Refresh is an operator concern and is
not model-callable in this release.

## Tuebingen Talks

Retain `public_talks` and `public_talk` as dedicated anonymous tools backed by
`talks.tuebingen.ai`. They do not appear as course results.

Enhance the existing public UI with talk-specific cards: title, speaker, chair or host,
start time, location, series, abstract availability, and an official detail link. Search
and detail keep separate empty and error states. The campus-discovery skill routes talk,
seminar, colloquium, and research-event questions to these tools before course discovery.

## University Mail

Add an independent `mail:read` connector and these tools:

- `mail_mailboxes` lists mailbox names and counts.
- `mail_mailbox` returns a bounded mailbox or query result with optional unread filter.
- `mail_message` fetches one explicitly selected message by mailbox and UID.

The list projection includes UID, sender, recipients where available, subject, received
time, unread state, and a short plain-text preview. Message detail includes sanitized
plain text and bounded attachment metadata. HTML bodies, remote images, tracking URLs,
inline executable content, raw headers, and attachment bytes are excluded initially.
`move_message` is not exposed.

Mail uses a dedicated session registry and revocation mapping. An authorization request
for `mail:read` authenticates Mail only, even though it uses the same University username
and password as other University systems.

## PPI Exam Protocols

Publish the wrapper's committed PPI implementation as a new package release before the
plugin dependency is updated. Do not depend on unreleased wrapper source.

Add an independent `ppi:read` connector and these tools:

- `ppi_lecture_catalog` lists available lecture protocols.
- `ppi_borrowed_lectures` lists protocols already borrowed by the user.
- `ppi_download_lecture` downloads one explicitly selected protocol as an MCP resource.

The PPI OAuth page renders a dedicated sign-in card and labels the password as the
separate PPI password. It never reuses the University password field implicitly. If an
authorization request contains both University and PPI scopes, the page renders separate
credential sections and requires the normalized ZDV username to match before sessions
share one plugin subject.

PPI signup, borrowing, and token requests are mutations and remain unavailable. Downloads
enforce a size ceiling, verify the expected content type, and expose only safe filename,
type, and size metadata alongside the resource.

## OAuth and Session Changes

- Add `mail:read` and `ppi:read` to supported scopes and protected-resource metadata.
- Generalize connector login fields into credential groups: University and PPI.
- Render only the credential groups required by the pending authorization request.
- Authenticate requested connectors transactionally; on failure, close every newly
  created session and leave prior sessions unchanged.
- Add independent registry prefixes and revocation handling for Mail and PPI.
- Keep access and refresh tokens opaque and scoped. Revoking one scope disconnects only
  that service.
- Return `invalid_token` OAuth challenges for absent or expired upstream sessions so the
  same conversation can reconnect without reinstalling the plugin.

## UI Components

- Discovery: responsive result cards with source badge, title, module code, term,
  instructors, match reason, and official-link affordance.
- Talks: research-event cards and chronological search results.
- Mail: privacy-marked mailbox list and selected-message detail; never render HTML.
- PPI: dedicated sign-in state, catalogue, borrowed state, and explicit download card.
- Every component handles loading, empty, partial, expired-session, and upstream-error
  states without displaying raw objects.

## Security Boundaries

- Restrict returned URLs to reviewed University and service origins.
- Apply recursive output stripping plus explicit projections for Mail and PPI.
- Bound query lengths, result counts, message text, attachment metadata, and downloads.
- Do not log credentials, message content, protocol contents, cookies, or authorization
  artifacts.
- Never cache private discovery, Mail, or PPI content across users.
- Keep all tool annotations read-only, non-destructive, and idempotent.

## Verification

Development follows red-green-refactor tests for each boundary:

1. Tool registration, exact scope, and independent authorization challenges.
2. Connecting Mail does not create Alma, ILIAS, Moodle, or PPI sessions.
3. PPI uses its own credential section and rejects mismatched combined identities.
4. Credentials are absent from stores, logs, MCP results, and errors.
5. Private discovery never enters a shared or persistent cache.
6. Mail HTML, tracking content, action fields, and raw headers are excluded.
7. PPI downloads enforce selection, origin, content type, and size boundaries.
8. Talks search and detail retain their dedicated public UI and skill routing.
9. Existing tools and OAuth flows remain unchanged.

Release gates remain formatter, linter, strict typing, full tests, line-count enforcement,
dependency audit, package build, Docker build, official skill validation, official plugin
validation, and GitHub Actions. Live connector checks require dedicated University and PPI
test accounts and must distinguish synthetic coverage from verified upstream behavior.

## Delivery Order

1. Release the committed wrapper PPI surface under a new package version.
2. Add source-scoped course discovery and Talks UI/routing enhancements.
3. Add Mail scope, session, safe projections, tools, and UI.
4. Generalize OAuth credential groups and add PPI scope, session, tools, and UI.
5. Update skills, privacy/security documentation, plugin version, local development
   install, and release validation.
