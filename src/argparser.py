"""Deprecated shim for the removed provider-era parser (removed in 0.8.0).

The old ``ArgParse`` class cannot be mapped onto the extension command model,
so it deliberately fails with a pointer to ``--help`` instead of pretending to
parse legacy flags.
"""

from eiga_cli.version import EMBEDDED_PLAYER_VERSION  # noqa: F401

__all__ = ["ArgParse", "EMBEDDED_PLAYER_VERSION"]


class ArgParse:
    def parse(self):
        raise SystemExit(
            "Legacy parser removed. Use `eiga-cli <extension-command> ...`. "
            "See --help."
        )
