from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from urllib.request import Request

import httpx
from rich.console import Console

from .api.errors import EigaError, ExtensionError, SelectionCancelled
from .api.types import MediaRequest
from .cli import _extract_globals, parse_argv
from .config import Config
from .extensions.loader import load_extensions
from .extensions.context import ExtensionAccess, ExtensionContext, ExtensionInfo
from .extensions.registry import ExtensionRegistry
from .media import Media
from .player import player_main
from .version import EMBEDDED_PLAYER_VERSION

console = Console()


def _print_extensions(result) -> None:
    root = result.root or "(none)"
    console.print(f"Extension directory: {root}")
    if not result.extensions:
        console.print("[yellow]No extensions found.[/yellow]")
        console.print("Set extensions_dir in config, or pass --extensions-dir PATH.")
        return
    console.print("")
    console.print("ID        STATUS    COMMANDS              NAME")
    for ext in result.extensions:
        commands = ", ".join(spec.name for spec in result.registry.by_extension.get(ext.manifest.id, [])) or "—"
        status = ext.status
        if ext.error:
            status = f"{status}: {ext.error}"
        console.print(f"{ext.manifest.id:<9} {status:<9} {commands:<21} {ext.manifest.name}")


def _print_extension_info(result, ext_id: str) -> int:
    for ext in result.extensions:
        if ext.manifest.id == ext_id:
            console.print(f"ID: {ext.manifest.id}")
            console.print(f"Name: {ext.manifest.name}")
            console.print(f"Version: {ext.manifest.version}")
            console.print(f"API: {ext.manifest.api}")
            console.print(f"Status: {ext.status}")
            console.print(f"Path: {ext.manifest.path}")
            console.print(f"Description: {ext.manifest.description}")
            if ext.manifest.requires:
                console.print(f"Requires: {', '.join(ext.manifest.requires)}")
            if ext.error:
                console.print(f"Error: {ext.error}")
            commands = result.registry.by_extension.get(ext.manifest.id, [])
            if commands:
                console.print("Commands:")
                for spec in commands:
                    aliases = f" (aliases: {', '.join(spec.aliases)})" if spec.aliases else ""
                    console.print(f"  - {spec.name}{aliases}: {spec.help}")
            return 0
    console.print(f"[red]Unknown extension: {ext_id}[/red]")
    return 2


def _resolve_extensions_dir(config: Config, override: str | None) -> Path | None:
    if override:
        return Path(override).expanduser()
    return config.core.extensions_dir


def _build_command_parser(registry: ExtensionRegistry, command_name: str):
    import argparse
    spec = registry.resolve(command_name)
    if spec is None:
        return None, None
    parser = argparse.ArgumentParser(prog=f"eiga-cli {spec.name}", description=spec.description or spec.help)
    spec.configure(parser)
    # global convenience flags accepted after command too
    parser.add_argument("-p", "--play", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("-d", "--download", action="store_true", help=argparse.SUPPRESS)
    return parser, spec


async def _run_command(config: Config, registry: ExtensionRegistry, modules: dict, spec, args, download: bool) -> int:
    # Merge extension defaults (manifest) with config overrides.
    settings = config.extension_settings(spec.extension_id)
    manifest = registry.manifests.get(spec.extension_id) if hasattr(registry, "manifests") else None
    if manifest is None:
        raise ExtensionError(f"Extension metadata missing for {spec.extension_id}")
    merged = dict(manifest.defaults)
    merged.update(settings)
    ext_info = ExtensionInfo(id=manifest.id, name=manifest.name, version=manifest.version,
                             api=manifest.api, description=manifest.description,
                             path=manifest.path or Path("."), manifest=manifest)
    headers = dict(config.headers)
    ext_headers = merged.get("headers")
    if isinstance(ext_headers, dict):
        for key, value in ext_headers.items():
            if isinstance(key, str) and isinstance(value, str) and "\r" not in key + value and "\n" not in key + value:
                headers[key] = value

    async with httpx.AsyncClient(follow_redirects=True, timeout=30, headers=headers) as client:
        from .api.cache import CatalogueCache
        from .api.fetch import Scraper
        from .api.prompts import Prompts
        from .logger import Logger
        cache_dir = config.core.cache_dir / "extensions" / spec.extension_id / "catalogue"
        data_dir = config.core.cache_dir / "extensions" / spec.extension_id / "data"
        cache = CatalogueCache(cache_dir, ttl_seconds=config.core.cache_ttl_seconds)
        ctx = ExtensionContext(
            extension=ext_info,
            config=config.core,
            settings=merged,
            http=client,
            scraper=Scraper(),
            cache=cache,
            prompts=Prompts(),
            log=Logger,
            console=console,
            download=download,
            data_dir=data_dir,
            cache_dir=cache_dir.parent,
            extensions=ExtensionAccess(modules),
        )
        result = await spec.handler(ctx, args)
        if not isinstance(result, MediaRequest):
            raise ExtensionError(f"Extension {spec.extension_id!r} returned an invalid result")

        # Assemble headers/cookies for the final URL.
        final_headers = dict(headers)
        for key, value in (result.headers or {}).items():
            if isinstance(key, str) and isinstance(value, str) and "\r" not in key + value and "\n" not in key + value:
                final_headers[key] = value
        if result.referer:
            final_headers["Referer"] = result.referer
        cookie_request = Request(result.url)
        client.cookies.jar.add_cookie_header(cookie_request)
        cookie = cookie_request.get_header("Cookie")
        if cookie:
            final_headers["Cookie"] = cookie

    media = Media(result.url, result.title, config.download_path, final_headers,
                  kind=result.kind, fallbacks=tuple(result.fallbacks))
    # filename hint: if provided, set output path name safely
    if result.filename:
        safe = Media._safe_name(Path(result.filename).stem)
        suffix = Path(result.filename).suffix or Path(media.filename).suffix or ".mp4"
        name = safe + suffix.lower()
        media.filename = name
        media.output_path = Media._available_path(media.download_dir / name)
    return 0 if media.process(download) else 1


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # Internal player modes must bypass normal parsing.
    if argv[:1] and argv[0] in ("--_yt-dlp", "--_play"):
        return player_main(argv)

    try:
        # Pre-scan for extensions dir / no-extensions / list / info without loading command handlers yet.
        # Also need to know if command exists for help.
        # First pass: extract globals and find command token.
        # We do a lightweight scan.
        extensions_dir_override = None
        no_extensions = False
        for i, token in enumerate(argv):
            if token == "--extensions-dir" and i + 1 < len(argv):
                extensions_dir_override = argv[i + 1]
            elif token.startswith("--extensions-dir="):
                extensions_dir_override = token.split("=", 1)[1]
            elif token == "--no-extensions":
                no_extensions = True

        config = Config()

        # Built-in extension management commands do not load extension code.
        globals_preview, rest_preview = _extract_globals(argv)
        if rest_preview and rest_preview[0] == "extensions":
            from .extensions.manager import cli_main as extensions_cli_main
            return extensions_cli_main(
                rest_preview[1:],
                _resolve_extensions_dir(config, globals_preview.extensions_dir),
            )

        root = None if no_extensions else _resolve_extensions_dir(config, extensions_dir_override)
        load_result = load_extensions(root)
        # attach manifests for context building
        load_result.registry.manifests = {ext.manifest.id: ext.manifest for ext in load_result.extensions}

        # --help with no command: print custom help including dynamic commands.
        if ("--help" in argv or "-h" in argv):
            # if command-specific help, let command parser handle later
            # detect command token roughly
            tokens = [a for a in argv if not a.startswith("-")]
            cmd = tokens[0] if tokens else None
            if cmd is None or load_result.registry.resolve(cmd) is None:
                from .cli import build_global_parser
                commands = [(spec.name, spec.help, spec.aliases) for spec in load_result.registry.commands.values()]
                parser = build_global_parser(commands)
                parser.print_help()
                if not load_result.extensions:
                    console.print(f"\n[dim]No extensions loaded. Configure extensions_dir or use --extensions-dir. Resolved: {root}[/dim]")
                return 0

        ns, globals_, command, command_argv = parse_argv(argv, load_result.registry)

        if globals_.list_extensions or ns.list_extensions:
            _print_extensions(load_result)
            return 0
        if globals_.extension_info or ns.extension_info:
            return _print_extension_info(load_result, globals_.extension_info or ns.extension_info)

        if command is None:
            # No command. Show help.
            from .cli import build_global_parser
            commands = [(spec.name, spec.help, spec.aliases) for spec in load_result.registry.commands.values()]
            parser = build_global_parser(commands)
            parser.print_help()
            return 2

        parser, spec = _build_command_parser(load_result.registry, command)
        if parser is None or spec is None:
            console.print(f"[red]Unknown command: {command}[/red]")
            return 2
        try:
            cmd_args = parser.parse_args(command_argv)
        except SystemExit as exc:
            return int(exc.code) if isinstance(exc.code, int) else 2

        # command-level play/download override
        download = not globals_.play
        if getattr(cmd_args, "play", False):
            download = False
        if getattr(cmd_args, "download", False):
            download = True
        if globals_.play and globals_.download:
            console.print("[red]--play and --download cannot be used together.[/red]")
            return 2

        return asyncio.run(_run_command(config, load_result.registry, load_result.modules, spec, cmd_args, download))

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted.[/yellow]")
        return 130
    except SelectionCancelled:
        console.print("\n[yellow]Selection cancelled.[/yellow]")
        return 130
    except (EigaError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        return 1
