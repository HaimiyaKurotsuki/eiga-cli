"""Deprecated shim -> :mod:`eiga_cli.config` (removed in 0.8.0)."""

from eiga_cli.config import Config, ConfigError, DEFAULT_CONFIG  # noqa: F401

__all__ = ["Config", "ConfigError", "DEFAULT_CONFIG"]
