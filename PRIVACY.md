# Privacy and data flow

## Public requests

Anonymous tools query already-public University of Tuebingen services through `tue-api-wrapper`. They do not load authentication state or local credential files.

## Linked Alma requests

Auth0 identifies the plugin user. A separate TLS browser form submits Alma credentials directly to the hosted service. The service creates an authenticated Alma cookie session, validates the account, and discards the submitted password. The OAuth token never contains Alma credentials or cookies.

The process stores only the authenticated client/session jar, keyed by the Auth0 subject, for up to eight hours. It is removed on disconnect, expiry, replacement, or process restart. v0.1 has no session database, analytics payload store, or private response cache.

Private tool results return only to the authenticated MCP caller. PDF contents are retrieved only after an explicit document request. Upstream signed URLs are not returned.

## Logs

Credentials, OAuth tokens, Alma cookies, portal HTML, signed URLs, document contents, and private tool payloads must not be logged. Operational logs may contain route/tool name, duration, outcome class, and a non-reversible rotating user pseudonym in a future observability layer.

## User controls

Use the disconnect link returned by `alma_connection_status` to remove the in-memory session. A process restart also removes all sessions. For security or privacy concerns, use the private reporting channel in [SECURITY.md](SECURITY.md).
