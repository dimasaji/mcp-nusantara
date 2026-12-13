"""Filesystem allowlist and path containment for V1.

Enforces normalized allowlisted filesystem roots and resolved-path containment
so no file read/write can escape the configured knowledge roots. Safe
streaming reads are provided through `read_bytes_safe`.
"""
from __future__ import annotations

import os
from pathlib import Path


class FilesystemError(ValueError):
    pass


# Roots that V1 is permitted to read/write. Relative paths are resolved against
# the process working directory at load time; symlinks inside roots are NOT
# followed for containment (is_symlink rejected separately by callers).
ALLOWED_ROOTS: tuple[Path, ...] = tuple(
    Path(p).resolve() for p in (
        os.getenv("NUSANTARA_KNOWLEDGE_ROOT", "data/knowledge"),
        os.getenv("NUSANTARA_SOURCE_ROOT", "data/knowledge/source-documents"),
        os.getenv("NUSANTARA_INBOX_ROOT", "data/knowledge/inbox"),
    )
)

# Allowed file extensions for uploads/ingest.
ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {".pdf", ".docx", ".txt", ".md", ".html", ".htm"}
)

# Maximum upload/ingest file size (bytes).
MAX_FILE_SIZE = int(os.getenv("NUSANTARA_MAX_FILE_SIZE", str(20 * 1024 * 1024)))


def _within_root(path: Path, root: Path) -> bool:
    """True if `path` resolves to a location inside `root` (inclusive)."""
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def safe_resolve(path: os.PathLike | str, *, root: Path | None = None) -> Path:
    """Resolve `path` and verify it is contained within `root` (default: any
    allowed root). Rejects symlinks, `..` escapes, and paths outside roots.

    The returned path is the resolved, absolute path.
    """
    raw = Path(path)
    # Reject symlinked path components anywhere under an allowed root to
    # prevent symlink escape attacks. Check the given path and its ancestors.
    try:
        if raw.is_symlink():
            raise FilesystemError("SYMLINK_NOT_ALLOWED")
    except OSError:
        pass
    ancestor = raw.parent
    while ancestor != ancestor.parent:
        try:
            if ancestor.is_symlink():
                raise FilesystemError("SYMLINK_NOT_ALLOWED")
        except OSError:
            pass
        ancestor = ancestor.parent

    # Resolve strictly.
    try:
        resolved = raw.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise FilesystemError(f"PATH_RESOLVE_FAILED:{exc}") from exc

    if resolved.is_symlink():
        raise FilesystemError("SYMLINK_NOT_ALLOWED")

    if root is None:
        roots = ALLOWED_ROOTS
    else:
        roots = (root,)

    contained = any(_within_root(resolved, r) for r in roots)
    if not contained:
        raise FilesystemError("PATH_OUTSIDE_ALLOWED_ROOT")

    return resolved


def allowed_extension(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def check_size(size_bytes: int) -> None:
    if size_bytes < 0:
        raise FilesystemError("NEGATIVE_FILE_SIZE")
    if size_bytes > MAX_FILE_SIZE:
        raise FilesystemError("FILE_TOO_LARGE_MAX_20MB")


def read_bytes_safe(path: os.PathLike | str, *, root: Path | None = None) -> bytes:
    """Read file bytes after containment validation. Rejects symlinks."""
    resolved = safe_resolve(path, root=root)
    if resolved.is_symlink():
        raise FilesystemError("SYMLINK_NOT_ALLOWED")
    check_size(resolved.stat().st_size)
    return resolved.read_bytes()
