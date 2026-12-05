"""Shared fail-closed authorization for privileged API operations."""
from __future__ import annotations

import hmac
import os
from functools import lru_cache
from pathlib import Path

from fastapi import Header, HTTPException
from dotenv import dotenv_values


@lru_cache(maxsize=1)
def _configured_file_token(path: Path) -> str | None:
    return dotenv_values(path, encoding="utf-8").get("NUSANTARA_ADMIN_TOKEN")


def require_admin(token: str | None) -> None:
    # Match V1 Settings' .env source even when Uvicorn was started without
    # --env-file. An explicit process value (including empty) takes precedence.
    expected = os.getenv("NUSANTARA_ADMIN_TOKEN")
    if expected is None:
        expected = _configured_file_token(Path('.env').resolve())
    if (
        not expected
        or len(expected) < 32
        or any(char.isspace() for char in expected)
        or expected.lower().startswith(("change-me", "changeme", "replace-me", "your-admin-token"))
    ):
        raise HTTPException(status_code=403, detail="admin token diperlukan")
    if not token or not hmac.compare_digest(
        token.encode("utf-8"), expected.encode("utf-8")
    ):
        raise HTTPException(status_code=403, detail="admin token diperlukan")


def require_admin_header(x_admin_token: str | None = Header(default=None)) -> None:
    """Authorize a route using its operator request header."""
    require_admin(x_admin_token)
