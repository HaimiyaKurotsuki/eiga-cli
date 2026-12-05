"""Simple cross-process lock for self-update/uninstall operations."""

from __future__ import annotations

import os
import time
from pathlib import Path

from .errors import SelfManageError


class UpdateLock:
    """A small on-disk lock. Not re-entrant; do not hold across re-exec."""

    def __init__(self, path: Path, *, stale_after: float = 3600.0):
        self.path = path
        self.stale_after = stale_after
        self._fd: int | None = None

    def acquire(self, timeout: float = 0.0) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + timeout
        while True:
            try:
                self._fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self._fd, f"pid={os.getpid()}\n".encode())
                return
            except FileExistsError:
                if self._is_stale() and self._break_stale():
                    continue
                if timeout <= 0 or time.monotonic() >= deadline:
                    raise SelfManageError(
                        f"Another eiga-cli update/install appears to be running "
                        f"(lock: {self.path}). If no process is using it, delete the lock file."
                    )
                time.sleep(0.2)

    def release(self) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        self.path.unlink(missing_ok=True)

    def _is_stale(self) -> bool:
        try:
            age = time.time() - self.path.stat().st_mtime
        except OSError:
            return False
        if age < self.stale_after:
            return False
        # If the PID is readable and alive, do not break it.
        try:
            text = self.path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return True
        for line in text.splitlines():
            if line.startswith("pid="):
                try:
                    pid = int(line.split("=", 1)[1].strip())
                except ValueError:
                    return True
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    return True
                except OSError:
                    return False
        return True

    def _break_stale(self) -> bool:
        try:
            self.path.unlink()
            return True
        except OSError:
            return False

    def __enter__(self) -> "UpdateLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()
