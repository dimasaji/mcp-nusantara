"""Shared fail-closed authorization for privileged API operations."""
from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path

from dotenv import dotenv_values
from fastapi import HTTPException

from app.security.operator import Operator, OperatorError, operator_store, require_operator


def require_admin(token: str | None) -> None:
    # Match V1 Settings' .env source even when Uvicorn was started without
    # --env-file. An explicit process value (including empty) takes precedence.
    expected = os.getenv("NUSANTARA_ADMIN_TOKEN")
    if expected is None:
        expected = dotenv_values(Path('.env'), encoding='utf-8').get('NUSANTARA_ADMIN_TOKEN')
    if not expected or not token or not hmac.compare_digest(
        token.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(status_code=403, detail="admin token diperlukan")


def audit_actor(operator: Operator | None) -> str | None:
    """Return a safe operator identifier for audit attribution, or None."""
    if operator is None:
        return None
    return operator.operator_id


def operator_id_from_token(token: str | None) -> str | None:
    """Derive a stable operator ID from the admin token for audit attribution.

    The shared admin token is not a per-operator credential, so we derive a
    pseudonymous operator ID from the token hash. This satisfies the contract
    requirement that every mutating action carries an operator ID for audit
    attribution, without requiring per-operator credentials to be provisioned.
    """
    if not token:
        return None
    return "op:" + hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]


__all__ = [
    "Operator",
    "OperatorError",
    "audit_actor",
    "operator_id_from_token",
    "operator_store",
    "require_admin",
    "require_operator",
]
