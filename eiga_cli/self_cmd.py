"""Built-in ``eiga-cli self`` commands (info/check/update/rollback/uninstall)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .selfmanage import (
    PackageManagedError,
    SelfManageError,
    check_update,
    install_paths,
    perform_rollback,
    perform_uninstall,
    perform_update,
    read_metadata,
)
from .selfmanage.managers import detect_package_manager
from .ui import console, error, info, warn
from .version import __version__


def _running_executable() -> Path:
    for candidate in (sys.argv[0], sys.executable):
        if candidate:
            path = Path(candidate).expanduser()
            if path.exists():
                try:
                    return path.resolve()
                except OSError:
                    return path
    return Path(sys.executable).resolve()


def build_info() -> dict:
    paths = install_paths()
    meta = read_metadata(paths.metadata)
    manager = detect_package_manager(_running_executable(), metadata=meta)
    info = {
        "version": __version__,
        "channel": (meta.channel if meta else ("package-manager" if manager else "unmanaged")),
        "managed": bool(meta and meta.managed),
        "exe": str(_running_executable()),
        "install": meta.to_dict() if meta else None,
        "paths": {
            "metadata": str(paths.metadata),
            "app_dir": str(paths.app_dir),
            "config_dir": str(paths.config_dir),
            "cache_dir": str(paths.cache_dir),
            "extensions_dir": str(paths.extensions_dir),
        },
    }
    if manager is not None:
        info["package_manager"] = {"name": manager.name, "upgrade_command": manager.upgrade_command}
    return info


def format_version_line() -> str:
    info = build_info()
    channel = info["channel"]
    parts = [f"eiga-cli {info['version']} ({channel})"]
    install = info.get("install") or {}
    if install.get("tag"):
        parts.append(f"tag {install['tag']}")
    if install.get("commit"):
        parts.append(f"commit {install['commit'][:12]}")
    parts.append(f"exe {info['exe']}")
    return "\n".join([
        parts[0],
        "  " + "  ".join(parts[1:]),
    ])


def _print_info(as_json: bool) -> int:
    data = build_info()
    if as_json:
        print(json.dumps(data, indent=2, sort_keys=True))
        return 0
    info(f"eiga-cli {data['version']}")
    console.print(f"channel:     {data['channel']}")
    install = data.get("install") or {}
    if install:
        for key in ("version", "tag", "ref", "commit", "source_url", "app_path", "exe_path", "installed_at"):
            value = install.get(key)
            if value:
                console.print(f"{key + ':':12} {value}")
    pm = data.get("package_manager")
    if pm:
        console.print(f"manager:     {pm['name']}")
        console.print(f"upgrade:     {pm['upgrade_command']}")
    paths = data["paths"]
    console.print(f"config:      {paths['config_dir']}")
    console.print(f"cache:       {paths['cache_dir']}")
    console.print(f"extensions:  {paths['extensions_dir']}")
    console.print(f"metadata:    {paths['metadata']}")
    return 0


def cli_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="eiga-cli self", description="Manage this eiga-cli install.")
    sub = parser.add_subparsers(dest="action", required=True, metavar="ACTION")

    info_p = sub.add_parser("info", help="Show install/version metadata")
    info_p.add_argument("--json", action="store_true")

    check_p = sub.add_parser("check-update", help="Check for a newer stable release without changing anything")
    check_p.add_argument("--version", metavar="X.Y.Z")
    check_p.add_argument("--tag", metavar="vX.Y.Z")
    check_p.add_argument("--pre", action="store_true", help="Include pre-releases")
    check_p.add_argument("--json", action="store_true")

    update_p = sub.add_parser("update", help="Check for and install an update (no-op when already current)")
    update_p.add_argument("--version", metavar="X.Y.Z")
    update_p.add_argument("--tag", metavar="vX.Y.Z")
    update_p.add_argument("--ref", metavar="REF", help="Source-channel git ref (explicit opt-in; always reapplies)")
    update_p.add_argument("--pre", action="store_true", help="Include pre-releases")
    update_p.add_argument("--force", action="store_true", help="Reinstall/reapply even when already up to date")
    update_p.add_argument("--dry-run", action="store_true")

    rollback_p = sub.add_parser("rollback", help="Restore the previous binary backup")
    rollback_p.add_argument("--dry-run", action="store_true")

    uninstall_p = sub.add_parser("uninstall", help="Remove this managed install")
    uninstall_p.add_argument("--purge", action="store_true", help="Also remove config, cache, and extensions")
    uninstall_p.add_argument("--yes", action="store_true")
    uninstall_p.add_argument("--dry-run", action="store_true")

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    try:
        if args.action == "info":
            return _print_info(args.json)

        if args.action == "check-update":
            result = check_update(version=args.version, tag=args.tag, pre=args.pre)
            payload = {
                "current_version": result.current_version,
                "channel": result.current_channel,
                "update_available": result.update_available,
                "target_version": result.target.version if result.target else None,
                "target_tag": result.target.tag if result.target else None,
                "release_url": result.target.html_url if result.target else None,
                "asset": result.asset_name,
                "reason": result.reason,
            }
            if args.json:
                print(json.dumps(payload, indent=2, sort_keys=True))
            else:
                if result.reason and not result.target:
                    print(result.reason)
                    return 1 if "not a managed install" in result.reason.lower() or "managed by" in result.reason.lower() else 0
                target = result.target
                if target and result.current_version != target.version:
                    print(f"Update available: {result.current_version} -> {target.version} ({target.tag})")
                    if target.html_url:
                        print(f"Release: {target.html_url}")
                    print("Run: eiga-cli self update")
                    return 10
                if target:
                    print(f"eiga-cli is up to date ({result.current_version}, {target.tag}).")
                else:
                    print(f"eiga-cli {result.current_version} ({result.current_channel})")
            return 10 if payload["update_available"] and payload["target_version"] != payload["current_version"] else 0

        if args.action == "update":
            print(perform_update(
                version=args.version, tag=args.tag, ref=args.ref,
                pre=args.pre, force=args.force, dry_run=args.dry_run,
            ))
            return 0

        if args.action == "rollback":
            if args.dry_run:
                print("Dry run: would restore the previous binary backup.")
                return 0
            print(perform_rollback())
            return 0

        if args.action == "uninstall":
            if not args.yes and not args.dry_run:
                print("This will remove the managed eiga-cli install (config/cache/extensions are kept unless --purge).")
                print("Re-run with --yes to proceed.")
                return 2
            print(perform_uninstall(purge=args.purge, dry_run=args.dry_run))
            return 0

    except PackageManagedError as exc:
        error(str(exc))
        return 1
    except SelfManageError as exc:
        error(str(exc))
        return 1

    return 2
