from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from time import time
from typing import Protocol

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_BYTES = 12


@dataclass(frozen=True)
class OAuthRecord:
    payload: dict[str, object]
    expires_at: float | None
    family: str | None


class OAuthStore(Protocol):
    def put(
        self,
        kind: str,
        key: str,
        payload: Mapping[str, object],
        *,
        expires_at: float | None = None,
        family: str | None = None,
    ) -> None: ...

    def get(self, kind: str, key: str) -> OAuthRecord | None: ...

    def delete(self, kind: str, key: str) -> bool: ...

    def delete_family(self, family: str) -> int: ...


class InMemoryOAuthStore:
    def __init__(self) -> None:
        self._records: dict[tuple[str, str], OAuthRecord] = {}
        self._lock = RLock()

    def put(
        self,
        kind: str,
        key: str,
        payload: Mapping[str, object],
        *,
        expires_at: float | None = None,
        family: str | None = None,
    ) -> None:
        record = OAuthRecord(dict(payload), expires_at, family)
        with self._lock:
            self._records[(kind, key)] = record

    def get(self, kind: str, key: str) -> OAuthRecord | None:
        with self._lock:
            record = self._records.get((kind, key))
            if record is not None and _expired(record.expires_at):
                self._records.pop((kind, key), None)
                return None
            return record

    def delete(self, kind: str, key: str) -> bool:
        with self._lock:
            return self._records.pop((kind, key), None) is not None

    def delete_family(self, family: str) -> int:
        with self._lock:
            matches = [
                key for key, value in self._records.items() if value.family == family
            ]
            for key in matches:
                self._records.pop(key, None)
            return len(matches)


class EncryptedSQLiteOAuthStore:
    """Encrypted OAuth metadata indexed by keyed hashes of opaque artifacts."""

    def __init__(self, path: Path, *, encryption_key: bytes) -> None:
        if len(encryption_key) != 32:
            raise ValueError("OAuth encryption key must contain exactly 32 bytes")
        self._path = path
        self._lookup_key = hmac.digest(encryption_key, b"oauth-lookup", "sha256")
        cipher_key = hmac.digest(encryption_key, b"oauth-encryption", "sha256")
        self._cipher = AESGCM(cipher_key)
        self._lock = RLock()
        self._initialize()

    def put(
        self,
        kind: str,
        key: str,
        payload: Mapping[str, object],
        *,
        expires_at: float | None = None,
        family: str | None = None,
    ) -> None:
        lookup = self._identifier(kind, key)
        family_id = self._family_identifier(family) if family else None
        serialized = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
        encrypted = self._encrypt(kind, lookup, serialized)
        with self._lock, self._connect() as connection:
            connection.execute(
                """
                INSERT INTO oauth_records
                    (kind, lookup_id, family_id, encrypted_payload, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(kind, lookup_id) DO UPDATE SET
                    family_id = excluded.family_id,
                    encrypted_payload = excluded.encrypted_payload,
                    expires_at = excluded.expires_at
                """,
                (kind, lookup, family_id, encrypted, expires_at),
            )

    def get(self, kind: str, key: str) -> OAuthRecord | None:
        lookup = self._identifier(kind, key)
        with self._lock, self._connect() as connection:
            row = connection.execute(
                """SELECT family_id, encrypted_payload, expires_at
                   FROM oauth_records WHERE kind = ? AND lookup_id = ?""",
                (kind, lookup),
            ).fetchone()
            if row is None:
                return None
            expires_at = float(row[2]) if row[2] is not None else None
            if _expired(expires_at):
                connection.execute(
                    "DELETE FROM oauth_records WHERE kind = ? AND lookup_id = ?",
                    (kind, lookup),
                )
                return None
        payload = self._decrypt(kind, lookup, bytes(row[1]))
        decoded = json.loads(payload)
        if not isinstance(decoded, dict):
            raise ValueError("stored OAuth payload is invalid")
        family = str(row[0]) if row[0] is not None else None
        return OAuthRecord(decoded, expires_at, family)

    def delete(self, kind: str, key: str) -> bool:
        lookup = self._identifier(kind, key)
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM oauth_records WHERE kind = ? AND lookup_id = ?",
                (kind, lookup),
            )
            return cursor.rowcount > 0

    def delete_family(self, family: str) -> int:
        family_id = self._family_identifier(family)
        with self._lock, self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM oauth_records WHERE family_id = ?", (family_id,)
            )
            return cursor.rowcount

    def _initialize(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        descriptor = os.open(self._path, os.O_CREAT | os.O_WRONLY, 0o600)
        os.close(descriptor)
        os.chmod(self._path, 0o600)
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS oauth_records (
                    kind TEXT NOT NULL,
                    lookup_id TEXT NOT NULL,
                    family_id TEXT,
                    encrypted_payload BLOB NOT NULL,
                    expires_at REAL,
                    PRIMARY KEY (kind, lookup_id)
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS oauth_family ON oauth_records(family_id)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=5)

    def _identifier(self, kind: str, key: str) -> str:
        return hmac.new(
            self._lookup_key, f"{kind}:{key}".encode(), hashlib.sha256
        ).hexdigest()

    def _family_identifier(self, family: str) -> str:
        return hmac.new(self._lookup_key, family.encode(), hashlib.sha256).hexdigest()

    def _encrypt(self, kind: str, lookup: str, payload: bytes) -> bytes:
        nonce = os.urandom(_NONCE_BYTES)
        aad = f"{kind}:{lookup}".encode()
        return nonce + self._cipher.encrypt(nonce, payload, aad)

    def _decrypt(self, kind: str, lookup: str, payload: bytes) -> bytes:
        if len(payload) <= _NONCE_BYTES:
            raise ValueError("encrypted OAuth payload is truncated")
        nonce = payload[:_NONCE_BYTES]
        try:
            return self._cipher.decrypt(
                nonce, payload[_NONCE_BYTES:], f"{kind}:{lookup}".encode()
            )
        except InvalidTag as error:
            raise ValueError("stored OAuth payload could not be decrypted") from error


def _expired(expires_at: float | None) -> bool:
    return expires_at is not None and expires_at <= time()
