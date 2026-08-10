# Encrypted service and OAuth state

The service can preserve OAuth authorization state and independently linked Alma, ILIAS,
Moodle, and PPI sessions across process restarts without retaining a password. University
Mail is deliberately memory-only and must be reconnected after a process restart.
Persistence is enabled only when both operator variables are present:

- `SERVICE_STATE_DATABASE_PATH`: a file on a writable persistent volume;
- `SERVICE_STATE_ENCRYPTION_KEY`: URL-safe base64 encoding of exactly 32 random bytes.

Generate the key once and place it in the host's secret manager:

```bash
python -c 'import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'
```

## Stored data

After successful service authentication, the service serializes only the selected connector's
`requests` cookie jar. Alma retains the legacy storage key for compatibility; ILIAS, Moodle,
and PPI use separate keyed namespaces. PPI cookies are revalidated before restored access is
accepted. The service never serializes the Mail client or its cookies, submitted username,
password, raw OAuth code or token, private tool result, portal HTML, or downloaded document.

The OAuth subject and every opaque code or token are converted into HMAC-SHA256 lookup identifiers. Cookie and OAuth metadata payloads are protected with AES-GCM using separately derived keys and associated data. SQLite therefore contains keyed identifiers, authenticated ciphertext, and expiry timestamps. Tampered records fail closed.

## Lifecycle

- A link creates or replaces one record per requested service for the OAuth subject.
- OAuth client registrations and unexpired grants survive a single-instance restart.
- Authorization codes are one-time; refresh exchanges rotate both token artifacts.
- Revocation removes the access and refresh pair.
- Successful private calls refresh any cookie changes without extending the fixed eight-hour deadline.
- A process restart reconstructs a fresh service client from each still-valid cookie jar.
- Upstream login redirects invalidate and remove only the affected service record.
- Disconnect and local expiry delete the record.
- Key rotation intentionally makes every existing record inaccessible; users must relink.

## Operating boundary

This SQLite implementation is for one application instance. Use a persistent local volume with restrictive ownership and back up the key separately from the database only if restart survival is required. Do not place the database on a shared network filesystem or scale multiple replicas against copies of it. In-memory mode remains available by omitting both persistence variables.
