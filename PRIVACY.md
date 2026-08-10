# Privacy and data flow

## Public requests

Anonymous tools query already-public University of Tuebingen services through `tue-api-wrapper`. They do not load authentication state or local credential files.

## Linked Alma requests

The project-owned OAuth service authorizes the agent without creating a plugin profile.
Its Alma login page submits credentials over TLS directly to the hosted service. Credential
values are never MCP tool arguments, model-visible output, or deployment configuration. The
service creates an authenticated Alma cookie session, validates the account, and discards
the submitted password. OAuth tokens never contain Alma credentials or cookies. Academic
data and later session controls can render in the isolated inline MCP Apps component.

The service retains the authenticated cookie jar for up to eight hours. When persistence is enabled, cookie jars and OAuth metadata are AES-GCM encrypted before SQLite storage. OAuth codes and tokens are indexed by keyed hashes rather than stored raw. The encryption key remains a deployment secret and is never written to the database. Records are removed on disconnect, expiry, token use, rotation, or revocation; password values are never stored.

Private tool results return only to the authenticated MCP caller. PDF contents are retrieved only after an explicit document request. Upstream signed URLs are not returned.

## Logs

Credentials, OAuth tokens, Alma cookies, portal HTML, signed URLs, document contents, and private tool payloads must not be logged. Operational logs may contain route/tool name, duration, outcome class, and a non-reversible rotating user pseudonym in a future observability layer.

## User controls

Use the inline disconnect action or the fallback link returned by
`alma_connection_status` to remove both active and persisted session state. Rotating the
session encryption key makes existing records inaccessible and requires every user to
relink. For security or privacy concerns, use the private reporting channel in
[SECURITY.md](SECURITY.md).
