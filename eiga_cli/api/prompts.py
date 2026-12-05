from __future__ import annotations

import argparse
from typing import Any, Sequence

from InquirerPy import inquirer
from InquirerPy.base import Choice

from .errors import SelectionCancelled
from .types import Link


def add_search_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-s", "--search", nargs="+", metavar="QUERY", help="Search query")
    parser.add_argument("-y", "--year", metavar="YEAR", help="Optional year filter")


async def choose_link(message: str, links: Sequence[Link],
                      labels: Sequence[str] | None = None) -> Link:
    """Keep Link objects out of InquirerPy's recursive Choice conversion."""
    names = list(labels) if labels is not None else [link.title for link in links]
    try:
        selected = await inquirer.fuzzy(
            message=message,
            choices=[Choice(value=index, name=name) for index, name in enumerate(names)],
        ).execute_async()
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc
    if not isinstance(selected, int) or not 0 <= selected < len(links):
        raise SelectionCancelled("No item selected.")
    return links[selected]


async def select(message: str, choices: Sequence[Choice], default: Any = None) -> Any:
    try:
        return await inquirer.select(message=message, choices=list(choices),
                                     default=default).execute_async()
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc


async def confirm(message: str, default: bool = False) -> bool:
    try:
        return bool(await inquirer.confirm(message=message, default=default).execute_async())
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc


async def text(message: str, default: str = "") -> str:
    try:
        return str(await inquirer.text(message=message, default=default).execute_async())
    except (KeyboardInterrupt, EOFError) as exc:
        raise SelectionCancelled("Selection cancelled.") from exc


class Prompts:
    choose_link = staticmethod(choose_link)
    select = staticmethod(select)
    confirm = staticmethod(confirm)
    text = staticmethod(text)
