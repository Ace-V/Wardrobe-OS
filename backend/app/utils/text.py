"""Text normalization utilities."""

from __future__ import annotations

import re


def slugify(value: str) -> str:
    """Convert display text into a URL/lookup-safe lowercase slug."""
    slug = value.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")
