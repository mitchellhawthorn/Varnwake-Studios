#!/usr/bin/env python3
"""Validate internal links and required compliance files for the static site."""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    ROOT / "chainfall/privacy.html",
    ROOT / "app-ads.txt",
    ROOT / "robots.txt",
    ROOT / "sitemap.xml",
    ROOT / "CNAME",
]


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        for key in ("href", "src", "poster"):
            if key in data:
                self.links.append(data[key])
        if "srcset" in data:
            for part in data["srcset"].split(","):
                url = part.strip().split(" ")[0]
                if url:
                    self.links.append(url)


def resolve(page: Path, link: str) -> Path | None:
    if link.startswith(("mailto:", "http://", "https://", "#", "data:")):
        return None
    parsed = urlsplit(link)
    path = unquote(parsed.path)
    if not path:
        return None
    if path.startswith("/"):
        target = ROOT / path.lstrip("/")
    else:
        target = (page.parent / path).resolve()
    if target.is_dir() or str(link).endswith("/"):
        target = target / "index.html"
    elif target.suffix == "":
        if (target / "index.html").exists():
            target = target / "index.html"
        elif target.with_suffix(".html").exists():
            target = target.with_suffix(".html")
        elif Path(str(target) + ".html").exists():
            target = Path(str(target) + ".html")
    return target


def main() -> int:
    missing_required = [str(path.relative_to(ROOT)) for path in REQUIRED if not path.exists()]
    if missing_required:
        print("Missing required files:", ", ".join(missing_required))
        return 1
    sitemap = (ROOT / "sitemap.xml").read_text()
    for needle in (
        "https://varnwake.com/chainfall/privacy",
        "https://varnwake.com/multiply-mayhem/privacy",
        "https://varnwake.com/shred-everything/privacy",
        "https://varnwake.com/dig-to-hell/privacy",
        "https://varnwake.com/legal/terms",
        "https://varnwake.com/chainfall/",
        "https://varnwake.com/",
    ):
        if needle not in sitemap:
            print("Sitemap missing", needle)
            return 1
    if "pub-9880182105205228" not in (ROOT / "app-ads.txt").read_text():
        print("app-ads.txt seller record missing")
        return 1
    broken = []
    checked = 0
    for page in sorted(ROOT.rglob("*.html")):
        parser = LinkParser()
        parser.feed(page.read_text())
        for link in parser.links:
            target = resolve(page, link)
            if target is None:
                continue
            checked += 1
            try:
                target.relative_to(ROOT)
            except ValueError:
                broken.append(f"{page.relative_to(ROOT)} -> {link} (escapes root)")
                continue
            if not target.exists():
                broken.append(f"{page.relative_to(ROOT)} -> {link}")
    print(f"Checked {checked} internal references")
    if broken:
        print("Broken links:")
        for item in broken:
            print(" ", item)
        return 1
    print("All internal links and compliance files verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
