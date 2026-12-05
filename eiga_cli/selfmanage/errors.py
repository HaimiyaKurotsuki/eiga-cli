"""Errors raised by install/self-update management."""

from __future__ import annotations


class SelfManageError(Exception):
    """A user-facing problem with reading, updating, or removing an install."""


class NotManagedError(SelfManageError):
    """The running install has no installer metadata and cannot self-update."""


class PackageManagedError(SelfManageError):
    """The install is owned by a package manager and must be upgraded there."""

    def __init__(self, manager: str, command: str):
        self.manager = manager
        self.command = command
        super().__init__(
            f"This install is managed by {manager}; upgrade it with:\n  {command}"
        )
