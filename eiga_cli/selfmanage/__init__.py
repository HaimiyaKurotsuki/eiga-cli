"""Self-install/update management for eiga-cli.

This package is intentionally dependency-light and safe to import from the CLI.
It does not perform network or filesystem mutations at import time.
"""

from .errors import NotManagedError, PackageManagedError, SelfManageError
from .metadata import InstallMetadata, read_metadata
from .paths import install_paths
from .updater import check_update, perform_rollback, perform_uninstall, perform_update

__all__ = [
    "InstallMetadata",
    "NotManagedError",
    "PackageManagedError",
    "SelfManageError",
    "check_update",
    "install_paths",
    "perform_rollback",
    "perform_uninstall",
    "perform_update",
    "read_metadata",
]
