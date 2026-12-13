"""Scrape one or more web pages into Markdown files.

Usage:
    uv run python scripts/scrape_page.py URL [URL ...]
    uv run python scripts/scrape_page.py --file urls.txt --workers 8 --out data
"""
import argparse
import asyncio
import hashlib
import re
from pathlib import Path

import httpx
import trafilatura

HEADERS = {"User-Agent": "rag-doc-scraper/0.1"}


class ScrapeError(Exception):
    pass


async def fetch(client: httpx.AsyncClient, url: str) -> str:
    try:
        response = await client.get(url)
        response.raise_for_status()
    except httpx.HTTPError as error:
        reason = str(error).splitlines()[0] if str(error) else type(error).__name__
        raise ScrapeError(f"download failed: {reason}") from error
    return response.text


def extract(html: str, url: str) -> tuple[str, dict]:
    # CPU-bound and synchronous, so the caller runs this in a worker thread.
    markdown = trafilatura.extract(
        html,
        url=url,
        output_format="markdown",
        include_tables=True,
        include_links=True,
        with_metadata=False,
    )
    if not markdown:
        raise ScrapeError("no content extracted (page may need JavaScript)")
    # Some pages put heading tags inside list items, giving "- ## Text". Drop the "##".
    markdown = re.sub(r"^(\s*(?:[-*]|\d+\.)\s+)#{1,6}\s+", r"\1", markdown, flags=re.MULTILINE)
    meta = trafilatura.extract_metadata(html, default_url=url)
    return markdown, {
        "title": (meta.title if meta and meta.title else url),
        "date": (meta.date if meta and meta.date else ""),
        "source": url,
    }


def save(markdown: str, meta: dict, out_dir: Path, used: set[str]) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", meta["title"].lower()).strip("-")[:80] or "page"
    if slug in used:  # two pages with the same title must not overwrite each other
        slug += "-" + hashlib.sha1(meta["source"].encode()).hexdigest()[:6]
    used.add(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    file = out_dir / f"{slug}.md"
    title = meta["title"].replace('"', "'")
    front = f'---\ntitle: "{title}"\nsource: {meta["source"]}\ndate: {meta["date"]}\n---\n\n'
    file.write_text(front + markdown, encoding="utf-8")
    return file


async def scrape(client, url, semaphore, out_dir, used) -> tuple[str, str]:
    """Return (url, 'saved path' or 'error message'). Never raises, so one bad URL can't stop the rest."""
    async with semaphore:  # caps simultaneous downloads and threads
        try:
            html = await fetch(client, url)
            markdown, meta = await asyncio.to_thread(extract, html, url)
            return url, f"saved {save(markdown, meta, out_dir, used)}"
        except ScrapeError as error:
            return url, f"FAILED {error}"


async def run(urls: list[str], workers: int, out_dir: Path) -> int:
    semaphore = asyncio.Semaphore(workers)
    used: set[str] = set()
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=20) as client:
        results = await asyncio.gather(*(scrape(client, u, semaphore, out_dir, used) for u in urls))
    for url, outcome in results:
        print(f"{outcome}  <-  {url}")
    return sum(outcome.startswith("FAILED") for _, outcome in results)


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape web pages into Markdown files.")
    parser.add_argument("urls", nargs="*", help="one or more URLs")
    parser.add_argument("--file", help="text file with one URL per line")
    parser.add_argument("--workers", type=int, default=5, help="max concurrent pages (default 5)")
    parser.add_argument("--out", default="data", help="output folder (default data)")
    args = parser.parse_args()

    urls = list(args.urls)
    if args.file:
        lines = Path(args.file).read_text(encoding="utf-8").splitlines()
        urls += [line.strip() for line in lines if line.strip() and not line.startswith("#")]
    urls = list(dict.fromkeys(urls))  # drop duplicates, keep order
    if not urls:
        parser.error("give at least one URL or --file")
    if args.workers < 1:
        parser.error("--workers must be at least 1")

    failures = asyncio.run(run(urls, args.workers, Path(args.out)))
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
