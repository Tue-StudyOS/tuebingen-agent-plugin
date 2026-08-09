# Privacy and data flow

## Public requests

Anonymous tools query already-public University of Tuebingen services through `tue-api-wrapper`. They do not load authentication state or local credential files.

## Linked Alma requests

Auth0 identifies the plugin user. A separate TLS browser form submits Alma credentials directly to the hosted service. The service creates an authenticated Alma cookie session, validates the account, and discards the submitted password. The OAuth token never contains Alma credentials or cookies.

The service retains only the authenticated cookie jar for up to eight hours. When persistence is enabled, the jar is AES-GCM encrypted before SQLite storage and addressed by a keyed hash of the Auth0 subject. The encryption key remains a deployment secret and is never written to the database. The record is removed on disconnect or expiry; password values are never stored.

Private tool results return only to the authenticated MCP caller. PDF contents are retrieved only after an explicit document request. Upstream signed URLs are not returned.

## Logs

Credentials, OAuth tokens, Alma cookies, portal HTML, signed URLs, document contents, and private tool payloads must not be logged. Operational logs may contain route/tool name, duration, outcome class, and a non-reversible rotating user pseudonym in a future observability layer.

## User controls

Use the disconnect link returned by `alma_connection_status` to remove both active and persisted session state. Rotating the session encryption key makes existing records inaccessible and requires every user to relink. For security or privacy concerns, use the private reporting channel in [SECURITY.md](SECURITY.md).
