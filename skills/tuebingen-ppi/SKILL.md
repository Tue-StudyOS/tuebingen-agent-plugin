---
name: tuebingen-ppi
description: Read the Tuebingen PPI exam-protocol catalogue, existing borrowed entitlements, and explicitly selected protocol archives. Use when a user asks about PPI exam protocols.
---

# Tuebingen PPI protocols

PPI is an independent account that uses the user's ZDV username and a separate PPI
password. Never reuse or request the University password in chat.

- `ppi_lecture_catalog` lists available lectures, protocol counts, existing borrowed state,
  and the informational token count.
- `ppi_borrowed_lectures` lists protocols the account has already borrowed and their
  availability window.
- `ppi_download_lecture` retrieves one explicitly selected, already-entitled ZIP archive.

Request only `ppi:read` and use the connector's dedicated sign-in form. Token counts are
informational. The plugin cannot create a PPI account, borrow a new protocol, or request
tokens. Do not imply that any of those actions occurred.
