# Privacy and data flow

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
service creates sessions only for the scopes requested by the client and discards the
submitted password. Alma, ILIAS, Moodle, and Mail use University credentials. PPI uses the
same ZDV username with a separate PPI password; when scopes from both credential groups are
requested together, their normalized ZDV usernames must match. OAuth tokens never contain
credentials or cookies. Each upstream service session is stored and revoked independently.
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

Credentials, OAuth tokens, upstream cookies, portal HTML, signed URLs, document contents, and private tool payloads must not be logged. Operational logs may contain route/tool name, duration, outcome class, and a non-reversible rotating user pseudonym in a future observability layer.

## User controls

Use the inline disconnect action or the fallback link returned by
`alma_connection_status` to remove Alma state. Removing or revoking a plugin connection
removes the upstream sessions covered by that token's scopes. Rotating the session encryption
key makes existing records inaccessible and requires every user to relink. For security or privacy concerns, use the private reporting channel in
[SECURITY.md](SECURITY.md).
