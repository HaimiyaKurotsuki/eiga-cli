from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from ..api.errors import ExtensionError

# Names owned by core. Extensions must not register these.
RESERVED_COMMANDS = frozenset({"extensions"})


@dataclass(frozen=True)
class CommandSpec:
    name: str
    help: str
    configure: Callable[[Any], None]
    handler: Callable[..., Awaitable[Any]]
    aliases: tuple[str, ...] = ()
    description: str = ""
    extension_id: str = ""


class ExtensionRegistry:
    def __init__(self) -> None:
        self.commands: dict[str, CommandSpec] = {}
        self.aliases: dict[str, str] = {}
        self.by_extension: dict[str, list[CommandSpec]] = {}
        self.manifests: dict[str, Any] = {}

    def add_command(self, *, name: str, help: str, configure, handler,
                    aliases: tuple[str, ...] | list[str] = (), description: str = "") -> None:
        ext_id = getattr(self, "_current_extension_id", "")
        names = (name, *aliases)
        for item in names:
            if not item or not item.replace("-", "").replace("_", "").isalnum():
                raise ExtensionError(f"Invalid command name {item!r}")
            if item in RESERVED_COMMANDS:
                raise ExtensionError(f"Command name {item!r} is reserved by core")
            if item in self.commands or item in self.aliases:
                raise ExtensionError(f"Command conflict: {item!r} is already registered")
        spec = CommandSpec(name=name, help=help, configure=configure, handler=handler,
                           aliases=tuple(aliases), description=description, extension_id=ext_id)
        self.commands[name] = spec
        self.by_extension.setdefault(ext_id, []).append(spec)
        for alias in aliases:
            self.aliases[alias] = name

    def resolve(self, name: str) -> CommandSpec | None:
        if name in self.commands:
            return self.commands[name]
        real = self.aliases.get(name)
        return self.commands.get(real) if real else None
