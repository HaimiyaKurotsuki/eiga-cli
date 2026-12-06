from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from urllib.request import Request

import httpx

from .api.errors import EigaError, ExtensionError, SelectionCancelled
from .api.types import MediaRequest
from .cli import _extract_globals, parse_argv
from .config import Config
from .extensions.loader import load_extensions
from .extensions.context import ExtensionAccess, ExtensionContext, ExtensionInfo
from .extensions.registry import ExtensionRegistry
from .media import Media
from .player import player_main
from .ui import console, error, info, warn
from .utils import safe_header_items


def _print_extensions(result) -> None:
    roots = result.roots or ([result.root] if result.root else [])
    if len(roots) == 1:
        info(f"Extension directory: {roots[0]}")
    elif roots:
        info("Extension directories:")
        for r in roots:
            info(f"  - {r}")
    else:
        info("Extension directory: (none)")
    if not result.extensions:
        warn("No extensions found.")
        info("Set extensions_dir in config, or pass --extensions-dir PATH.")
        return
    console.print("")
    console.print("ID        STATUS    COMMANDS              NAME")
    for ext in result.extensions:
        commands = ", ".join(spec.name for spec in result.registry.by_extension.get(ext.manifest.id, [])) or "—"
        status = ext.status
        if ext.error:
            status = f"{status}: {ext.error}"
        console.print(f"{ext.manifest.id:<9} {status:<9} {commands:<21} {ext.manifest.name}")


def _print_version() -> None:
    from .self_cmd import format_version_line
    print(format_version_line())


def _print_extension_info(result, ext_id: str) -> int:
    for ext in result.extensions:
        if ext.manifest.id == ext_id:
            info(f"ID: {ext.manifest.id}")
            info(f"Name: {ext.manifest.name}")
            info(f"Version: {ext.manifest.version}")
            info(f"API: {ext.manifest.api}")
            info(f"Status: {ext.status}")
            info(f"Path: {ext.manifest.path}")
            info(f"Description: {ext.manifest.description}")
            if ext.manifest.requires:
                info(f"Requires: {', '.join(ext.manifest.requires)}")
            if ext.error:
                error(f"Error: {ext.error}")
            commands = result.registry.by_extension.get(ext.manifest.id, [])
            if commands:
                info("Commands:")
                for spec in commands:
                    aliases = f" (aliases: {', '.join(spec.aliases)})" if spec.aliases else ""
                    console.print(f"  - {spec.name}{aliases}: {spec.help}")
            return 0
    error(f"Unknown extension: {ext_id}")
    return 2


def _resolve_extensions_dirs(config: Config, override: str | list[str] | None) -> list[Path]:
    if override:
        if isinstance(override, str):
            items = [override]
        else:
            items = list(override)
        dirs: list[Path] = []
        for item in items:
            # Support pathsep-separated values for convenience.
            for part in str(item).split(os.pathsep):
                part = part.strip()
                if part:
                    dirs.append(Path(part).expanduser())
        # Deduplicate preserving order.
        seen: set[Path] = set()
        unique: list[Path] = []
        for d in dirs:
            if d in seen:
                continue
            seen.add(d)
            unique.append(d)
        return unique
    return list(config.core.extensions_dirs)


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
    parser.add_argument("--print-url", action="store_true", help=argparse.SUPPRESS)
    return parser, spec


async def _run_command(config: Config, registry: ExtensionRegistry, modules: dict, spec, args,
                       download: bool, *, print_url: bool = False) -> int:
    # Merge extension defaults (manifest) with config overrides.
    settings = config.extension_settings(spec.extension_id)
    manifest = registry.manifests.get(spec.extension_id)
    if manifest is None:
        raise ExtensionError(f"Extension metadata missing for {spec.extension_id}")
    merged = dict(manifest.defaults)
    merged.update(settings)
    ext_info = ExtensionInfo(id=manifest.id, name=manifest.name, version=manifest.version,
                             api=manifest.api, description=manifest.description,
                             path=manifest.path or Path("."), manifest=manifest)
    headers = dict(config.headers)
    for key, value in safe_header_items(merged.get("headers")):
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
        for key, value in safe_header_items(result.headers):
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

    if print_url:
        print(media.url)
        return 0

    # Polished summary
    try:
        kind_label = "Stream" if result.kind == "stream" else ("Magnet" if str(result.url).startswith("magnet:") else "Media")
        info(f"Resolved ({kind_label}): {result.title or 'Untitled'}")
    except Exception:
        pass
    console.print(f"Final URL: {media.url}", markup=False, soft_wrap=True)
    action = "download" if download else ("play/stream" if result.kind != "stream" else "stream")
    info(f"Next action: {action}")
    return 0 if media.process(download) else 1


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # Internal player modes must bypass normal parsing.
    if argv[:1] and argv[0] in ("--_yt-dlp", "--_play"):
        return player_main(argv)

    try:
        config = Config()

        # Built-in commands that do not load extension code.
        globals_preview, rest_preview = _extract_globals(argv)
        if globals_preview.show_version:
            _print_version()
            return 0
        if rest_preview and rest_preview[0] == "extensions":
            from .extensions.manager import cli_main as extensions_cli_main
            resolved = _resolve_extensions_dirs(config, globals_preview.extensions_dir)
            primary = resolved[0] if resolved else (config.core.extensions_dir or Path("."))
            return extensions_cli_main(
                rest_preview[1:],
                primary,
                config.config_path,
            )
        if rest_preview and rest_preview[0] == "self":
            from .self_cmd import cli_main as self_cli_main
            return self_cli_main(rest_preview[1:])

        roots = [] if globals_preview.no_extensions else _resolve_extensions_dirs(
            config, globals_preview.extensions_dir
        )
        load_result = load_extensions(roots)

        # --help with no command: print custom help including dynamic commands.
        if ("--help" in argv or "-h" in argv):
            # if command-specific help, let command parser handle later
            tokens = [a for a in argv if not a.startswith("-")]
            cmd = tokens[0] if tokens else None
            if cmd in ("extensions", "self"):
                pass  # handled above / by command itself
            elif cmd is None or load_result.registry.resolve(cmd) is None:
                from .cli import build_global_parser
                commands = [(spec.name, spec.help, spec.aliases) for spec in load_result.registry.commands.values()]
                parser = build_global_parser(commands)
                parser.print_help()
                if not load_result.extensions:
                    resolved = ", ".join(str(p) for p in (load_result.roots or [])) or "(none)"
                    warn(f"No extensions loaded. Configure extensions_dirs/extensions_dir or use --extensions-dir. Resolved: {resolved}")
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
            error(f"Unknown command: {command}")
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

        print_url = globals_.print_url or getattr(cmd_args, "print_url", False)
        return asyncio.run(
            _run_command(config, load_result.registry, load_result.modules, spec, cmd_args, download,
                         print_url=print_url)
        )

    except KeyboardInterrupt:
        warn("Interrupted.")
        return 130
    except SelectionCancelled:
        warn("Selection cancelled.")
        return 130
    except (EigaError, ValueError) as exc:
        error(str(exc))
        return 1
