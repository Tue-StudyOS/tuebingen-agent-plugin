# Encrypted Alma session storage

v0.2 can preserve linked Alma sessions across process restarts without retaining a university password. Persistence is enabled only when both operator variables are present:

- `ALMA_SESSION_DATABASE_PATH`: a file on a writable persistent volume;
- `ALMA_SESSION_ENCRYPTION_KEY`: URL-safe base64 encoding of exactly 32 random bytes.

Generate the key once and place it in the host's secret manager:

```bash
python -c 'import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'
```

## Stored data

After successful Alma authentication, the service serializes only the `requests` cookie jar. It does not serialize the submitted username, password, OAuth bearer token, private tool result, portal HTML, or downloaded document.

The OAuth subject is converted into an HMAC-SHA256 lookup identifier. The cookie payload is protected with AES-GCM using a separately derived key and the lookup identifier as associated data. SQLite therefore contains a keyed identifier, authenticated ciphertext, and expiry timestamp. Tampered records fail closed.

## Lifecycle

- A link creates or replaces one record for the OAuth subject.
- Successful private calls refresh any cookie changes without extending the fixed eight-hour deadline.
- A process restart reconstructs a fresh `AlmaClient` from a still-valid cookie jar.
- Alma login redirects invalidate and remove the record.
- Disconnect and local expiry delete the record.
- Key rotation intentionally makes every existing record inaccessible; users must relink.

## Operating boundary

This SQLite implementation is for one application instance. Use a persistent local volume with restrictive ownership and back up the key separately from the database only if restart survival is required. Do not place the database on a shared network filesystem or scale multiple replicas against copies of it. In-memory mode remains available by omitting both persistence variables.
