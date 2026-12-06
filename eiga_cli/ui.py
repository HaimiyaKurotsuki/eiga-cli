"""Shared terminal UI helpers for consistent, semantic output.

Keep this module lightweight and dependency-light (Rich only). Avoid provider/site branding.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from rich.console import Console
from rich.theme import Theme

UI_THEME = Theme(
    {
        "info": "cyan",
        "success": "green",
        "warning": "yellow",
        "error": "bold red",
        "action": "cyan",
        "muted": "dim",
        "header": "bold",
        "label": "bold cyan",
    }
)

console = Console(theme=UI_THEME)


def info(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="info", markup=markup, **kwargs)


def success(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="success", markup=markup, **kwargs)


def warn(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="warning", markup=markup, **kwargs)


def error(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="error", markup=markup, **kwargs)


def detail(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="muted", markup=markup, **kwargs)


def header(message: Any, *, markup: bool = True, **kwargs: Any) -> None:
    console.print(message, style="header", markup=markup, **kwargs)


def print_kv(key: str, value: Any, *, key_style: str = "muted", value_style: str = "") -> None:
    """Print a simple key: value line with consistent styling."""
    if value_style:
        console.print(f"{key}: ", style=key_style, end="")
        console.print(str(value), style=value_style)
    else:
        console.print(f"{key}: {value}", style=key_style if key_style == "muted" else "")


@contextmanager
def status(message: str, *, spinner: str = "dots") -> Iterator[None]:
    """Show a spinner/status for a sync block. Stops before prompts are shown by caller control."""
    with console.status(message, spinner=spinner):
        yield


__all__ = [
    "UI_THEME",
    "console",
    "info",
    "success",
    "warn",
    "error",
    "detail",
    "header",
    "print_kv",
    "status",
]
