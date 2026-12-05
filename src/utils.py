"""Deprecated shim -> :mod:`eiga_cli.utils` (removed in 0.8.0)."""

from eiga_cli.utils import (  # noqa: F401
    canonical_url,
    is_secure_url,
    is_valid,
    normalized,
    secure_url,
)

__all__ = ["canonical_url", "is_secure_url", "is_valid", "normalized", "secure_url"]
