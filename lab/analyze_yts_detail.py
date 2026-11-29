"""Throwaway structural analysis of saved YTSRS detail/search pages."""

from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

ROOT = Path(__file__).parent / "output"


def short(value, limit=120):
    return " ".join((value or "").split())[:limit]


def soup_of(name):
    return BeautifulSoup((ROOT / name).read_text(encoding="utf-8", errors="replace"), "lxml")


def ancestors(element):
    out = []
    for parent in list(element.parents)[:5]:
        if parent.name == "[document]":
            break
        cls = ".".join(parent.get("class", []))
        out.append(parent.name + ("." + cls if cls else ""))
    return " < ".join(out)


for name in ("detail.html", "search.html", "movies_query.html"):
    soup = soup_of(name)
    print(f"\n========== {name} ==========")
    print(" title:", short(soup.title.get_text(" ", strip=True) if soup.title else None))
    print(" canonical:", (soup.find("link", rel="canonical") or {}).get("href"))

    magnets = [a for a in soup.select("a[href]") if a.get("href", "").startswith("magnet:")]
    print(f"\n magnets: {len(magnets)}")
    for a in magnets[:12]:
        href = a.get("href", "")
        print("   text:", short(a.get_text(" ", strip=True), 90))
        print("   href:", short(href, 150))
        print("   attrs:", {k: v for k, v in a.attrs.items() if k != "href"})
        print("   path:", ancestors(a))

    for selector in ("video[src]", "source[src]", "iframe[src]", "[data-src]", "[data-url]",
                     "a[download]", "a[href*='.m3u8']", "a[href*='.mp4']"):
        rows = soup.select(selector)
        if rows:
            print(f"\n {selector}: {len(rows)}")
            for row in rows[:8]:
                print("   ", short(str(row), 220))

    ids = Counter(e.get("id") for e in soup.find_all(attrs={"id": True}))
    interesting = [f"#{k} x{v}" for k, v in ids.items()
                   if any(t in k.lower() for t in ("torrent", "watch", "trailer", "search", "result", "pagination", "filter"))]
    print("\n interesting ids:", interesting[:40])

    tables = soup.select("table")
    print(" tables:", len(tables))
    for table in tables[:2]:
        headers = [short(th.get_text(" ", strip=True), 30) for th in table.select("th")]
        rows = [[short(td.get_text(" ", strip=True), 40) for td in tr.select("td")]
                for tr in table.select("tr")[:4]]
        print("   headers:", headers)
        for row in rows:
            print("   row:", row)

    cards = soup.select("div.card.group")
    print(" cards:", len(cards))
    for card in cards[:4]:
        a = card.select_one("a.block")
        h3 = card.select_one("h3")
        print("   ", dict(card.attrs), "->", short(a.get("title") if a else None), "|", short(h3.get_text(" ", strip=True) if h3 else None))

    pages = [a for a in soup.select("a[href]") if any(t in a.get("href", "") for t in ("page=", "/page/")) or a.get("rel") == "next"]
    print(" pagination-like:", len(pages))
    for a in pages[:10]:
        print("   ", short(a.get_text(" ", strip=True)), "->", a.get("href"), "class=", a.get("class"))

    forms = soup.select("form[action]")
    print(" forms with action:", len(forms))
    for form in forms[:5]:
        print("   ", form.get("action"), form.get("method"), short(form.get_text(" ", strip=True), 80))
