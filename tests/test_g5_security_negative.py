"""G5 Security & governance negative tests.

Verifies fail-closed controls:
- Filesystem path traversal / symlink escape rejected.
- Oversize and disallowed file types rejected.
- Outbound egress denied for non-approved non-loopback hosts.
- Operator authentication fail-closed (bad/missing credentials).
"""
from __future__ import annotations

import os
import pathlib
import tempfile

import pytest

from app.security.egress import egress_policy
from app.security.filesystem import (
    MAX_FILE_SIZE,
    FilesystemError,
    allowed_extension,
    check_size,
    read_bytes_safe,
    safe_resolve,
)
from app.security.operator import OperatorStore, require_operator


# ---------------------------------------------------------------------------
# Filesystem containment (traversal / symlink / size / type)
# ---------------------------------------------------------------------------
def _tmp_root() -> pathlib.Path:
    return pathlib.Path(tempfile.mkdtemp(prefix="nus-g5-"))


def test_filesystem_traversal_blocked():
    root = _tmp_root()
    inner = root / "sub"
    inner.mkdir()
    (inner / "ok.txt").write_text("data")
    # Normal read inside root OK
    resolved = safe_resolve(inner / "ok.txt", root=root)
    assert resolved.read_text() == "data"
    # Traversal outside root rejected
    with pytest.raises(FilesystemError):
        safe_resolve(inner / ".." / ".." / "escape.txt", root=root)


def test_filesystem_symlink_blocked():
    root = _tmp_root()
    (root / "real.txt").write_text("real")
    link = root / "link.txt"
    os.symlink(root / "real.txt", link)
    with pytest.raises(FilesystemError):
        safe_resolve(link, root=root)
    with pytest.raises(FilesystemError):
        read_bytes_safe(link, root=root)


def test_filesystem_oversize_blocked():
    with pytest.raises(FilesystemError):
        check_size(MAX_FILE_SIZE + 1)
    check_size(MAX_FILE_SIZE)


def test_filesystem_disallowed_type():
    assert allowed_extension("doc.pdf") is True
    assert allowed_extension("doc.txt") is True
    assert allowed_extension("doc.exe") is False
    assert allowed_extension("doc.sh") is False


def test_read_bytes_safe_traversal_blocked():
    root = _tmp_root()
    (root / "a.txt").write_text("aa")
    with pytest.raises(FilesystemError):
        read_bytes_safe(root / ".." / "a.txt", root=root)


# ---------------------------------------------------------------------------
# Egress policy (fail-closed)
# ---------------------------------------------------------------------------
def test_egress_loopback_allowed():
    assert egress_policy.is_allowed("http://127.0.0.1:11434") is True
    assert egress_policy.is_allowed("http://localhost:11434") is True


def test_egress_external_denied_by_default():
    assert egress_policy.is_allowed("https://evil.example.com") is False
    assert egress_policy.is_allowed("http://openrouter.ai") is False
    with pytest.raises(__import__("app.security.egress", fromlist=["EgressError"]).EgressError):
        egress_policy.require_allowed("https://evil.example.com", context="test")


def test_egress_require_allowed_ok():
    egress_policy.require_allowed("http://127.0.0.1:11434", context="ollama")


def test_egress_bad_scheme_denied():
    assert egress_policy.is_allowed("ftp://127.0.0.1") is False


# ---------------------------------------------------------------------------
# Operator authentication (fail-closed)
# ---------------------------------------------------------------------------
def test_operator_auth_valid():
    store = OperatorStore()
    op = store.register_operator(
        operator_id="op-test-1",
        role="reviewer",
        credential="super-secret-credential",
    )
    assert op.role == "reviewer"
    authed = store.authenticate("op-test-1", "super-secret-credential")
    assert authed is not None
    assert authed.operator_id == "op-test-1"


def test_operator_auth_wrong_credential():
    store = OperatorStore()
    store.register_operator(operator_id="op-test-2", role="viewer", credential="pass")
    assert store.authenticate("op-test-2", "wrong") is None


def test_operator_auth_missing_operator():
    store = OperatorStore()
    store.register_operator(operator_id="op-test-3", role="viewer", credential="pass")
    assert store.authenticate("op-nonexistent", "pass") is None


def test_operator_revoked():
    store = OperatorStore()
    store.register_operator(operator_id="op-test-4", role="admin", credential="pass")
    assert store.revoke("op-test-4") is True
    assert store.authenticate("op-test-4", "pass") is None


def test_operator_rotation():
    store = OperatorStore()
    store.register_operator(operator_id="op-test-5", role="approver", credential="old")
    op = store.rotate("op-test-5", "new")
    assert op is not None
    assert store.authenticate("op-test-5", "old") is None
    assert store.authenticate("op-test-5", "new") is not None


def test_require_operator_fail_closed():
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        require_operator(None)
    assert exc.value.status_code == 401
    with pytest.raises(HTTPException) as exc:
        require_operator("badtoken")
    assert exc.value.status_code == 401


def test_require_operator_role_denied():
    from fastapi import HTTPException

    import app.security.operator as op_mod
    store = OperatorStore()
    store.register_operator(operator_id="op-role", role="viewer", credential="pass")
    orig = op_mod.operator_store
    op_mod.operator_store = store
    try:
        from app.security.auth import require_operator as req
        # viewer is not in admin roles -> 403
        with pytest.raises(HTTPException) as exc:
            req("op-role:pass", required_roles=("admin",))
        assert exc.value.status_code == 403
        # viewer IS in viewer roles -> OK
        op = req("op-role:pass", required_roles=("viewer",))
        assert op.role == "viewer"
    finally:
        op_mod.operator_store = orig


def test_require_operator_wrong_role_blocked():
    from fastapi import HTTPException

    import app.security.operator as op_mod
    store = OperatorStore()
    store.register_operator(operator_id="op-role2", role="viewer", credential="pass")
    orig = op_mod.operator_store
    op_mod.operator_store = store
    try:
        from app.security.auth import require_operator as req
        with pytest.raises(HTTPException) as exc:
            req("op-role2:pass", required_roles=("admin", "approver"))
        assert exc.value.status_code == 403
    finally:
        op_mod.operator_store = orig
