"""Minimal hello-world extension (starter template).

Copy this folder, rename `hello`/`eiga_ext_hello`/the command, then point it at
a real source. It returns a MediaRequest; core handles play/download.
"""

from __future__ import annotations

import argparse

from eiga_cli.api import Link, MediaRequest, NoResultsError, add_search_args, choose_link


def configure_parser(parser: argparse.ArgumentParser) -> None:
    # Adds the standard -s/--search and -y/--year args.
    add_search_args(parser)
    parser.add_argument("--latest", action="store_true", help="Show a demo item")


async def run(ctx, args) -> MediaRequest:
    query = " ".join(args.search) if args.search else None
    base_url = str(ctx.settings.get("base_url", "https://example.invalid")).rstrip("/")

    # Replace this with real fetch/parse logic (see ctx.http / ctx.scraper).
    items = [
        ("Hello World (2024)", f"{base_url}/hello-2024.mp4"),
        ("Hello Again (2023)", f"{base_url}/hello-2023.mp4"),
    ]
    if query:
        needle = query.casefold()
        items = [(title, url) for title, url in items if needle in title.casefold()]
    if not items:
        raise NoResultsError("No matches. Try a different --search term.")

    choices = [Link(title=title, url=url, referer=base_url) for title, url in items]
    chosen = await choose_link("Select an item (type to filter):", choices)

    # Return a MediaRequest; core handles play/download. Do NOT call the player.
    return MediaRequest(
        url=chosen.url,
        title=chosen.title,
        referer=chosen.referer,
        kind="media",
    )


def register(registry) -> None:
    registry.add_command(
        name="hello",
        aliases=("hi",),
        help="Minimal hello extension",
        configure=configure_parser,
        handler=run,
        description="A copy-paste starter extension.",
    )
