"""Per-operator identity and role-based authorization for V1.

Provides a fail-closed operator store: hashed credentials, roles
(viewer/reviewer/approver/admin), credential expiry, revocation and rotation,
and operator-ID audit attribution for mutating actions.

The shared legacy admin token (require_admin) remains available for backward
compatibility but is not the authoritative production identity; new mutating
operations should route through require_operator.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException

OPERATOR_ROLES = ("viewer", "reviewer", "approver", "admin")
DEFAULT_TTL_SECONDS = 8 * 60 * 60  # 8 jam


class OperatorError(ValueError):
    pass


@dataclass(frozen=True)
class Operator:
    """Immutable operator identity snapshot."""

    operator_id: str
    role: str
    created_at: str
    expires_at: str
    revoked: bool = False


@dataclass
class OperatorRecord:
    """Mutable store entry (credential hash + metadata)."""

    operator_id: str
    role: str
    credential_hash: str
    created_at: str
    expires_at: str
    revoked: bool = False
    rotated_at: str | None = None


class OperatorStore:
    """Thread-safe in-memory operator store.

    In production this is backed by a persisted, encrypted credential store;
    for V1 the store is initialized from operator seed environment variables
    and never logs credentials or hashes.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._operators: dict[str, OperatorRecord] = {}
        self._seed_from_env()

    # ------------------------------------------------------------------ seed
    def _seed_from_env(self) -> None:
        """Bootstrap from NUSANTARA_OPERATOR_<ROLE>_HASH (sha256 of credential).

        Environment variables are never logged. A missing/invalid seed leaves
        the store empty; operators must be added through register_operator.
        """
        for role in OPERATOR_ROLES:
            env_var = f"NUSANTARA_OPERATOR_{role.upper()}_HASH"
            credential_hash = os.getenv(env_var)
            if not credential_hash:
                continue
            operator_id = f"op-{role}-01"
            now = datetime.now(UTC)
            expires = now + timedelta(seconds=DEFAULT_TTL_SECONDS)
            self._operators[operator_id] = OperatorRecord(
                operator_id=operator_id,
                role=role,
                credential_hash=credential_hash,
                created_at=now.isoformat(),
                expires_at=expires.isoformat(),
            )

    # ------------------------------------------------------------------ API
    def register_operator(
        self,
        *,
        operator_id: str,
        role: str,
        credential: str,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
    ) -> Operator:
        """Register a new operator with a hashed credential.

        The raw credential is never stored or logged.
        """
        if role not in OPERATOR_ROLES:
            raise OperatorError("ROLE_INVALID")
        if not operator_id or not credential:
            raise OperatorError("OPERATOR_ID_OR_CREDENTIAL_REQUIRED")
        now = datetime.now(UTC)
        expires = now + timedelta(seconds=ttl_seconds)
        record = OperatorRecord(
            operator_id=operator_id,
            role=role,
            credential_hash=self._hash(credential),
            created_at=now.isoformat(),
            expires_at=expires.isoformat(),
        )
        with self._lock:
            self._operators[operator_id] = record
        return self._to_operator(record)

    def authenticate(self, operator_id: str, credential: str) -> Operator | None:
        """Fail-closed authentication; returns Operator or None."""
        if not operator_id or not credential:
            return None
        with self._lock:
            record = self._operators.get(operator_id)
        if record is None:
            return None
        if record.revoked:
            return None
        try:
            expires = datetime.fromisoformat(record.expires_at)
        except ValueError:
            return None
        if datetime.now(UTC) >= expires:
            return None
        if not hmac.compare_digest(
            record.credential_hash.encode("utf-8"),
            self._hash(credential).encode("utf-8"),
        ):
            return None
        return self._to_operator(record)

    def get(self, operator_id: str) -> Operator | None:
        with self._lock:
            record = self._operators.get(operator_id)
        if record is None or record.revoked:
            return None
        return self._to_operator(record)

    def revoke(self, operator_id: str) -> bool:
        with self._lock:
            record = self._operators.get(operator_id)
            if record is None:
                return False
            record.revoked = True
            return True

    def rotate(self, operator_id: str, new_credential: str, *,
               ttl_seconds: int = DEFAULT_TTL_SECONDS) -> Operator | None:
        with self._lock:
            record = self._operators.get(operator_id)
            if record is None or record.revoked:
                return None
            now = datetime.now(UTC)
            record.credential_hash = self._hash(new_credential)
            record.expires_at = (now + timedelta(seconds=ttl_seconds)).isoformat()
            record.rotated_at = now.isoformat()
            return self._to_operator(record)

    def list_operator_ids(self) -> list[str]:
        with self._lock:
            return [oid for oid, rec in self._operators.items() if not rec.revoked]

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _hash(credential: str) -> str:
        return hashlib.sha256(credential.encode("utf-8")).hexdigest()

    def _to_operator(self, record: OperatorRecord) -> Operator:
        return Operator(
            operator_id=record.operator_id,
            role=record.role,
            created_at=record.created_at,
            expires_at=record.expires_at,
            revoked=record.revoked,
        )


# Global store (process-local). Tests construct their own store for isolation.
operator_store = OperatorStore()


def require_operator(
    token: str | None,
    *,
    required_roles: tuple[str, ...] = OPERATOR_ROLES,
) -> Operator:
    """Fail-closed operator authentication + role check.

    `token` is expected as "<operator_id>:<credential>". Returns the
    authenticated Operator or raises HTTPException 401/403.
    """
    if not token or ":" not in token:
        raise HTTPException(status_code=401, detail="operator credentials diperlukan")
    operator_id, credential = token.split(":", 1)
    operator = operator_store.authenticate(operator_id, credential)
    if operator is None:
        raise HTTPException(status_code=401, detail="kredensial operator tidak valid")
    if operator.role not in required_roles:
        raise HTTPException(status_code=403, detail="operator tidak memiliki izin")
    return operator
