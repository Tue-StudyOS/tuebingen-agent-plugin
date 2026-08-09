# Changelog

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
