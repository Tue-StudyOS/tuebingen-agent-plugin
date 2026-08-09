from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_BYTES = 12


@dataclass(frozen=True)
class StoredSession:
    payload: bytes
    expires_at: float


class SessionStoreError(RuntimeError):
    pass


class EncryptedSQLiteSessionStore:
    """Encrypted session records with keyed, non-reversible subject identifiers."""

    def __init__(self, path: Path, *, encryption_key: bytes) -> None:
        if len(encryption_key) != 32:
            raise ValueError("session encryption key must contain exactly 32 bytes")
        self._path = path
        self._lookup_key = hmac.digest(encryption_key, b"subject-lookup", "sha256")
        cipher_key = hmac.digest(encryption_key, b"session-encryption", "sha256")
        self._cipher = AESGCM(cipher_key)
        self._lock = RLock()
        self._initialize()

    def put(self, subject: str, payload: bytes, expires_at: float) -> None:
        identifier = self._identifier(subject)
        encrypted = self._encrypt(identifier, payload)
        try:
            with self._lock, self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO alma_sessions (subject_id, encrypted_payload, expires_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(subject_id) DO UPDATE SET
                        encrypted_payload = excluded.encrypted_payload,
                        expires_at = excluded.expires_at
                    """,
                    (identifier, encrypted, expires_at),
                )
        except sqlite3.Error as error:
            raise SessionStoreError("could not persist Alma session") from error

    def get(self, subject: str) -> StoredSession | None:
        identifier = self._identifier(subject)
        try:
            with self._lock, self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT encrypted_payload, expires_at
                    FROM alma_sessions
                    WHERE subject_id = ?
                    """,
                    (identifier,),
                ).fetchone()
            if row is None:
                return None
            return StoredSession(
                payload=self._decrypt(identifier, bytes(row[0])),
                expires_at=float(row[1]),
            )
        except (InvalidTag, sqlite3.Error, ValueError) as error:
            raise SessionStoreError("could not restore Alma session") from error

    def delete(self, subject: str) -> bool:
        try:
            with self._lock, self._connect() as connection:
                cursor = connection.execute(
                    "DELETE FROM alma_sessions WHERE subject_id = ?",
                    (self._identifier(subject),),
                )
                return cursor.rowcount > 0
        except sqlite3.Error as error:
            raise SessionStoreError("could not delete Alma session") from error

    def _initialize(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            descriptor = os.open(self._path, os.O_CREAT | os.O_WRONLY, 0o600)
            os.close(descriptor)
            os.chmod(self._path, 0o600)
            with self._connect() as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS alma_sessions (
                        subject_id TEXT PRIMARY KEY,
                        encrypted_payload BLOB NOT NULL,
                        expires_at REAL NOT NULL
                    )
                    """
                )
        except (OSError, sqlite3.Error) as error:
            raise SessionStoreError("could not initialize session database") from error

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=5)

    def _identifier(self, subject: str) -> str:
        return hmac.new(
            self._lookup_key, subject.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def _encrypt(self, identifier: str, payload: bytes) -> bytes:
        nonce = os.urandom(_NONCE_BYTES)
        return nonce + self._cipher.encrypt(nonce, payload, identifier.encode("ascii"))

    def _decrypt(self, identifier: str, payload: bytes) -> bytes:
        if len(payload) <= _NONCE_BYTES:
            raise ValueError("encrypted session payload is truncated")
        nonce = payload[:_NONCE_BYTES]
        return self._cipher.decrypt(
            nonce, payload[_NONCE_BYTES:], identifier.encode("ascii")
        )
