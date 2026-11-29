from pathlib import Path
import httpx


def save_webpage(url: str, output_path: str | Path = "page.html", timeout: float = 15.0) -> Path:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    with httpx.Client(headers=headers, follow_redirects=True, timeout=timeout) as client:
        response = client.get(url)
        response.raise_for_status()

        # Use response.text for decoded string or response.content for raw bytes
        dest.write_text(response.text, encoding=response.encoding or "utf-8")

    return dest


if __name__ == "__main__":
    saved_file = save_webpage("https://en.ytsrs.bz/", "output/ytsrs.html")
    print(f"Saved to {saved_file}")