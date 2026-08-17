# Privacy and data flow

Effective date: 10 August 2026

The data controller and service operator for a personally published deployment is Sebastian
Boehler. Uni Tuebingen StudyOS is an unofficial community project, not a University of Tuebingen
service. If another organization deploys the software, that operator must publish a policy that
accurately names its own role, infrastructure, retention, and contact channels.

## Data categories and purposes

- **Public queries and filters:** course keywords, dates, campus locations, room intervals, and
  similar request parameters are used only to query the selected public source and return the
  requested result.
- **Authentication data:** a University or PPI username and password are processed only long
  enough to authenticate the explicitly selected upstream services. Passwords are discarded
  immediately. The normalized username is converted to a keyed, non-reversible pseudonymous
  subject and the raw username is discarded.
- **Connected-service sessions:** service cookies and the minimum client state required to make
  later read requests are held separately for Alma, ILIAS, Moodle, Mail, and PPI.
- **OAuth data:** client registration metadata, scopes, short-lived authorization requests and
  codes, opaque access and refresh grants, and their keyed pseudonymous subject are used to link a
  compatible agent client to the selected service sessions.
- **Requested University records:** profile, course, timetable, assessment, report, learning,
  Mail, and PPI fields are processed only to answer the requested tool call. They are not placed in
  a shared cache or used for advertising, profiling, model training, or sale.
- **Network and security data:** the host and reverse proxy necessarily process IP addresses,
  timestamps, routes, response status, and rate-limit state to deliver and protect the service.
  Application logs must follow the minimization rules below.

## Recipient categories

- The selected University service receives the credentials and requests needed to create and use
  its own authenticated session.
- The compatible ChatGPT, Codex, or MCP client receives only the bounded result requested by the
  user. Credentials, cookies, OAuth artifacts, and authenticated portal HTML are excluded.
- The deployment's infrastructure providers may process encrypted traffic metadata and stored
  encrypted state as necessary to host, proxy, monitor, and back up the service. Operators must
  identify their actual providers before publishing this policy.

No data is disclosed to advertisers or data brokers.

## Retention

- Submitted passwords exist only for the active authentication request and are never persisted.
- Pending OAuth authorization requests expire after 10 minutes; authorization codes after 5
  minutes; access grants after 1 hour; refresh grants after 30 days or earlier revocation.
- Upstream sessions expire after at most 8 hours or earlier disconnect, OAuth revocation, upstream
  expiry, corruption, or key rotation. Mail sessions are always memory-only.
- Requested tool results, documents, and PPI archives are not retained in an application-level
  result cache. The receiving client controls any conversation-side retention after delivery.
- Rate-limit entries expire with their five-minute window. Production proxy and operational log
  retention must be configured and disclosed by the deployment operator before public use.
- Dynamic OAuth client metadata may remain while that client is supported; it contains client
  configuration rather than University credentials or student records.

## Public requests

Anonymous tools query already-public University of Tuebingen services through
`tue-api-wrapper`. This includes published canteen menus, building-directory records,
study-room descriptions, availability intervals, course records, and research talks. They do
not load authentication state, submit reservations, or read local credential files. Public
responses retain source and retrieval metadata and may render in the isolated campus MCP Apps
component.

## Linked university-service requests

The project-owned OAuth service authorizes the agent without creating a plugin profile.
Its login page submits credentials over TLS directly to the hosted service. Credential
values are never MCP tool arguments, model-visible output, or deployment configuration. The
service presents the scopes requested by the client and creates sessions only for the subset the
user confirms. In the bundled Codex flow, Mail and PPI are not initially selected. Submitted
passwords are discarded immediately. Alma, ILIAS, Moodle, and Mail use University credentials. PPI uses the
same ZDV username with a separate PPI password; when scopes from both credential groups are
requested together, their normalized ZDV usernames must match. OAuth tokens never contain
credentials or cookies and cannot gain additional scopes during token refresh. Each upstream
service session is stored and revoked independently.
Private data can render in the isolated inline MCP Apps component.

The service retains each authenticated upstream session for up to eight hours. When
persistence is enabled, Alma, ILIAS, Moodle, and PPI cookie jars plus OAuth metadata are
AES-GCM encrypted before SQLite storage. Mail clients and Mail cookies are never serialized or
persisted. OAuth codes and tokens are indexed by keyed hashes rather than stored raw. The
encryption key remains a deployment secret and is never written to the database. Service
records are removed on disconnect, expiry, or revocation of their scoped token; password
values are never stored. A restored PPI cookie is revalidated before private data is served.

Private tool results return only to the authenticated MCP caller. PDF contents and PPI ZIP
archives are retrieved only after an explicit document request. Upstream signed URLs are not
returned. No room-booking commit or other write tool exists in this release; future write
actions require a separate confirmation and authorization design.

The plugin returns bounded structured records rather than authenticated portal HTML.
Connected-service records are recursively stripped of action URLs, credentials, cookies,
hidden payloads, and session keys; known sensitive models such as Moodle course details use
explicit safe fields. Mail results omit HTML, remote content, raw headers, attachment bytes,
and action URLs. PPI archives must be non-empty ZIP responses and are capped at 20 MiB. Raw
HTML can contain unrelated personal data, hidden navigation state, and untrusted markup and is
never returned. Private course discovery is computed per request and is not stored in a shared
index.

## Logs

Credentials, OAuth tokens, upstream cookies, portal HTML, signed URLs, document contents, and
private tool payloads must not be logged. Operational logs may contain route/tool name, duration,
outcome class, and a non-reversible rotating user pseudonym. This release does not include
advertising, analytics, or a user-behavior profiling layer.

## User controls

Use the inline disconnect action or the fallback link returned by
`alma_connection_status` to remove Alma state. Removing or revoking a plugin connection
removes the upstream sessions covered by that token's scopes. Rotating the session encryption
key makes existing records inaccessible and requires every user to relink. For security or privacy concerns, use the private reporting channel in
[SECURITY.md](SECURITY.md). Product and privacy support channels are listed in
[SUPPORT.md](SUPPORT.md).
