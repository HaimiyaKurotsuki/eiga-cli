"""Throwaway structural analysis of the saved YTSRS home page."""

from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

HTML = Path(__file__).parent / "output/ytsrs.html"
soup = BeautifulSoup(HTML.read_text(encoding="utf-8", errors="replace"), "lxml")


def short(value, limit=90):
    text = " ".join((value or "").split())
    return text[:limit] + ("..." if len(text) > limit else "")


def show(title, rows, limit=40):
    print(f"\n== {title} ({len(rows)}) ==")
    for row in rows[:limit]:
        print(" ", row)


print("== DOCUMENT ==")
print(" title:", soup.title.get_text(strip=True) if soup.title else None)
link = soup.find("link", rel="canonical")
print(" canonical:", link.get("href") if link else None)
meta = soup.find("meta", attrs={"name": "description"})
print(" description:", short(meta.get("content")) if meta else None)
print(" lines/bytes:", len(HTML.read_text(encoding='utf-8').splitlines()), HTML.stat().st_size)

show("STYLESHEETS", [s.get("href") for s in soup.select("link[rel=stylesheet]")], 20)
show("SCRIPTS (src)", [s.get("src") for s in soup.select("script[src]")], 30)

print("\n== FORMS ==")
for form in soup.select("form"):
    controls = []
    for ctl in form.select("input, select, textarea, button"):
        controls.append(
            f"<{ctl.name} type={ctl.get('type') or ctl.name} name={ctl.get('name')!r} "
            f"placeholder={ctl.get('placeholder')!r} value={short(ctl.get('value'), 30)!r}>"
        )
    print(f" action={form.get('action')!r} method={form.get('method')!r} class={form.get('class')}")
    for control in controls[:15]:
        print("   ", control)
    print("    text:", short(form.get_text(" ", strip=True), 120))

classes = Counter()
for element in soup.find_all(True):
    value = element.get("class")
    if value:
        classes[(element.name, tuple(value))] += 1
show("TOP CLASS PATTERNS", [f"{tag}.{'.'.join(c)} x{n}" for (tag, c), n in classes.most_common(70)], 70)

anchors = defaultdict(list)
for a in soup.select("a[href]"):
    href = a.get("href", "")
    parts = urlsplit(href)
    key = parts.path if parts.netloc.startswith("en.ytsrs.bz") or not parts.netloc else f"EXTERNAL:{parts.netloc}{parts.path}"
    anchors[key].append((short(a.get_text(" ", strip=True), 60), href, a.get("class")))
print("\n== LINK PATH GROUPS ==")
for path, rows in sorted(anchors.items(), key=lambda item: -len(item[1]))[:60]:
    print(f" {path!r}: {len(rows)}")
    for text, href, cls in rows[:3]:
        print(f"    {text!r} -> {href} class={cls}")

print("\n== MOVIE-LIKE ANCHORS ==")
movie_anchors = [
    (short(a.get_text(" ", strip=True), 70), a.get("href"), a.get("class"))
    for a in soup.select("a[href]")
    if any(token in a.get("href", "").lower() for token in ("/movie", "/movies", "/browse", "/title", "/view", "/torrent"))
]
show("MOVIE-LIKE", [f"{t!r} -> {h} class={c}" for t, h, c in movie_anchors], 50)

pagination = [
    (short(a.get_text(" ", strip=True)), a.get("href"), a.get("rel"), a.get("class"))
    for a in soup.select("a[href]")
    if a.get("rel") or any(token in " ".join(a.get("class", [])) for token in ("page", "pagination", "next", "prev"))
    or a.get_text(" ", strip=True).isdigit()
]
show("PAGINATION-LIKE", [f"{t!r} -> {h} rel={r} class={c}" for t, h, r, c in pagination], 50)

print("\n== JSON-LD ==")
for script in soup.select("script[type='application/ld+json']"):
    print(" ", short(script.get_text(" ", strip=True), 300))

print("\n== INLINE SCRIPT URL/API HINTS ==")
hints = []
for script in soup.select("script:not([src])"):
    text = script.get_text(" ", strip=True)
    for token in ("/api", "list_movies", "fetch(", "XMLHttpRequest", ".json", "ajax", "search", "page="):
        if token.lower() in text.lower():
            hints.append((token, short(text, 250)))
            break
show("SCRIPT HINTS", [f"{token}: {text}" for token, text in hints], 30)

print("\n== SELECTOR COUNTS ==")
for selector in (".f a", ".folder a", ".dlink a", "a.coral", ".pagination a", ".pagecontent a",
                 ".movie", ".movie-card", ".card", ".item", ".poster", ".title", ".year",
                 ".rating", ".quality", ".genre", "[data-url]", "[data-href]", "iframe[src]",
                 "video[src]", "source[src]", "form[action]"):
    print(f" {selector}: {len(soup.select(selector))}")
