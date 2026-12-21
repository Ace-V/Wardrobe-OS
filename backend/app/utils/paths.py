"""Filesystem path helpers with traversal protection."""

from __future__ import annotations

from pathlib import Path


class PathTraversalError(ValueError):
    """Raised when a relative path attempts to escape its allowed base directory."""


def resolve_safe_path(base_dir: Path, relative_path: str | Path) -> Path:
    """Resolve ``relative_path`` within ``base_dir`` and reject escapes.

    Raises:
        PathTraversalError: If the path is absolute or resolves outside ``base_dir``.
    """
    candidate = Path(relative_path)
    if candidate.is_absolute():
        raise PathTraversalError(f"Absolute paths are not permitted: {relative_path!r}")

    resolved_base = base_dir.resolve()
    resolved_target = (resolved_base / candidate).resolve()

    if not resolved_target.is_relative_to(resolved_base):
        raise PathTraversalError(
            f"Path escapes base directory '{resolved_base}': {relative_path!r}"
        )

    return resolved_target
