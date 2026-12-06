from __future__ import annotations

import argparse
from dataclasses import dataclass

from .version import EMBEDDED_PLAYER_VERSION, __version__


@dataclass
class GlobalArgs:
    play: bool
    download: bool
    extensions_dir: list[str] | None
    list_extensions: bool
    extension_info: str | None
    no_extensions: bool
    log_level: str
    show_version: bool = False
    print_url: bool = False


def _extract_globals(argv: list[str]) -> tuple[GlobalArgs, list[str]]:
    play = False
    download = False
    extensions_dir: list[str] | None = None
    list_extensions = False
    extension_info = None
    no_extensions = False
    log_level = "warning"
    show_version = False
    print_url = False
    rest: list[str] = []
    it = iter(argv)
    for token in it:
        # `eiga-cli self` owns its own options. Stop extracting globals here so
        # e.g. `self update --version X.Y.Z` reaches the subcommand instead of
        # being mistaken for the global `--version` flag.
        if token == "self":
            rest.append(token)
            rest.extend(it)
            break
        if token in ("-p", "--play"):
            play = True
        elif token in ("-d", "--download"):
            download = True
        elif token == "--no-extensions":
            no_extensions = True
        elif token == "--list-extensions":
            list_extensions = True
        elif token == "--log-level":
            log_level = next(it, "warning")
        elif token.startswith("--log-level="):
            log_level = token.split("=", 1)[1]
        elif token == "--extensions-dir":
            value = next(it, None)
            if value is not None:
                extensions_dir = (extensions_dir or []) + [value]
        elif token.startswith("--extensions-dir="):
            extensions_dir = (extensions_dir or []) + [token.split("=", 1)[1]]
        elif token == "--extension-info":
            extension_info = next(it, None)
        elif token.startswith("--extension-info="):
            extension_info = token.split("=", 1)[1]
        elif token in ("-V", "--version"):
            show_version = True
        elif token == "--print-url":
            print_url = True
        else:
            rest.append(token)
    # If both set, prefer explicit play? argparse used mutually exclusive; keep that rule.
    if play and download:
        raise SystemExit("error: --play and --download cannot be used together")
    return GlobalArgs(play=play, download=download, extensions_dir=extensions_dir,
                      list_extensions=list_extensions, extension_info=extension_info,
                      no_extensions=no_extensions, log_level=log_level,
                      show_version=show_version, print_url=print_url), rest


def build_global_parser(commands: list[tuple[str, str, tuple[str, ...]]]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eiga-cli",
        description="Source-neutral runtime for discovering and resolving media via extensions.",
        add_help=True,
    )
    parser.add_argument("-V", "--version", action="store_true",
                        help="Show eiga-cli version and install info")
    parser.add_argument("--player-version", action="version",
                        version=f"eiga-player {EMBEDDED_PLAYER_VERSION}",
                        help="Show the version of the embedded eiga-player")
    parser.add_argument("-p", "--play", action="store_true", help="Play/stream instead of download")
    parser.add_argument("-d", "--download", action="store_true", help="Download (default)")
    parser.add_argument("--print-url", action="store_true",
                        help="Print the resolved/final URL and exit (no download/play)")
    parser.add_argument("--extensions-dir", metavar="PATH", action="append",
                        help="Override extension directory (repeatable; first match wins on duplicate IDs)")
    parser.add_argument("--list-extensions", action="store_true", help="List discovered extensions")
    parser.add_argument("--extension-info", metavar="ID", help="Show extension details")
    parser.add_argument("--no-extensions", action="store_true", help="Do not load extensions")
    parser.add_argument("--log-level", default="warning", choices=["error", "warning", "info", "debug"])
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.add_parser("extensions", help="Install, list, update, remove, or configure extensions")
    sub.add_parser("self", help="Show install info, check for updates, update, or uninstall")
    for name, help_text, aliases in commands:
        sub.add_parser(name, help=help_text, aliases=list(aliases), add_help=False)
    return parser


def parse_argv(argv: list[str], registry) -> tuple[argparse.Namespace, GlobalArgs, str | None, list[str]]:
    globals_, rest = _extract_globals(argv)
    commands = [(spec.name, spec.help, spec.aliases) for spec in registry.commands.values()]
    parser = build_global_parser(commands)
    # Parse only to learn command/help; command-specific args parsed by extension parser.
    # We pass rest but command parser is add_help=False placeholder; unknown args belong to command.
    ns, unknown = parser.parse_known_args(rest)
    command = ns.command
    # unknown contains command-specific args (and maybe command itself positionally handled)
    command_argv = unknown
    return ns, globals_, command, command_argv
