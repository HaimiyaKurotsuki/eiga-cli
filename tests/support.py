"""Shared helpers for the offline extension tests.

Not a test module: ``unittest`` discovery imports it as a normal helper.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

_COUNTER = itertools.count()


def write_demo_extension(
    root: Path,
    ext_id: str = "demo",
    *,
    version: str = "0.1.0",
    api: str = ">=1.0,<2.0",
    module: str | None = None,
    command: str | None = None,
    description: str | None = None,
    referer: str | None = None,
    extra: dict | None = None,
) -> Path:
    """Write a minimal loadable extension tree at ``root/ext_id``.

    The module name is unique per call so importlib's ``sys.modules`` cache
    cannot leak one test's extension into another. Returns the extension dir.
    """
    command = command or ext_id
    module = module or f"eiga_ext_{ext_id}_{next(_COUNTER)}"
    description = description or f"{ext_id} test extension"
    referer_arg = f", referer={referer!r}" if referer else ""

    extension = root / ext_id
    module_dir = extension / module
    module_dir.mkdir(parents=True)

    manifest = {
        "schema_version": 1,
        "id": ext_id,
        "name": ext_id.title(),
        "version": version,
        "api": api,
        "description": description,
        "module": module,
    }
    manifest.update(extra or {})
    (extension / "eiga-extension.json").write_text(json.dumps(manifest), encoding="utf-8")

    (module_dir / "__init__.py").write_text(
        "from eiga_cli.api import MediaRequest, add_search_args\n"
        "def configure_parser(parser):\n"
        "    add_search_args(parser)\n"
        "async def run(ctx, args):\n"
        f"    return MediaRequest(url='https://example.invalid/{ext_id}.mp4', "
        f"title={ext_id.title()!r}{referer_arg})\n"
        "def register(registry):\n"
        f"    registry.add_command(name={command!r}, help={ext_id!r}, "
        "configure=configure_parser, handler=run)\n",
        encoding="utf-8",
    )
    return extension
