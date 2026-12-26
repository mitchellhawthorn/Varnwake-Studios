#!/usr/bin/env python3
"""Render the Boredom Slayers catalogue to static GitHub Pages HTML."""
from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://varnwake.com/"
HOME = ROOT / "index.html"
CATALOGUE = ROOT / "arcade/catalogue.json"
CONFIG = ROOT / "arcade/site-config.json"
SITEMAP = ROOT / "sitemap.xml"
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
STAGE_LABELS = {
    "internal-testing": "Internal testing",
    "preparing-release": "Preparing for release",
    "coming-soon": "Coming soon",
    "available": "Available",
}

PILLARS = (
    ("Effortlessly simple", "Pick it up in seconds and get straight to the good part."),
    ("Visually captivating", "Distinctive worlds, satisfying animation and effects worth watching."),
    ("Ridiculously fun", "Short rounds that make it hard to stop at one."),
)


def load_json(path: Path):
    return json.loads(path.read_text())


def game_route(game: dict) -> str:
    override = game.get("route_override")
    if override:
        return override if override.endswith("/") else f"{override}/"
    return f'arcade/{game["slug"]}/'


def prefix_for(route: str) -> str:
    return "../" * route.strip("/").count("/") + ("../" if route.strip("/") else "")


def href_from(route: str, target: str) -> str:
    if target.startswith(("http://", "https://", "mailto:", "#")):
        return target
    if target.startswith("/"):
        return target
    return prefix_for(route) + target


def image(data, prefix, sizes, eager=False):
    variants = ", ".join(f"{prefix}{path} {width}w" for width, path in data.get("variants", []))
    responsive = f' srcset="{escape(variants)}" sizes="{escape(sizes)}"' if variants else ""
    priority = 'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"'
    focal = data.get("focal_point")
    style = f' style="object-position:{escape(focal)}"' if focal else ""
    return (
        f'<img src="{escape(prefix + data["src"])}"{responsive} '
        f'alt="{escape(data["alt"])}" width="{data["width"]}" height="{data["height"]}" {priority}{style}>'
    )


def art(data, prefix, sizes, eager=False):
    credit = data.get("credit")
    label = f'<span class="art-label">{escape(credit)}</span>' if credit else ""
    focal = data.get("focal_point", "center center")
    return (
        f'<div class="card-art" style="--art-pos:{escape(focal)}">'
        f'{image(data, prefix, sizes, eager)}{label}</div>'
    )


def pillars():
    items = "".join(f"<li><strong>{title}</strong><span>{copy}</span></li>" for title, copy in PILLARS)
    return f'<ul class="arcade-pillars">{items}</ul>'


def arcade_intro():
    return (
        "<p>Waiting for your food? Stuck at the airport? On a lunch break, or visiting the in-laws? "
        "Boredom Slayers makes beautifully crafted arcade games for life's slow moments.</p>"
    )


def game_card(game, prefix, featured=False):
    route = prefix + game_route(game)
    tags = " ".join(game.get("tags", []))
    stage = game.get("release_stage", "")
    featured_class = " is-featured" if featured else ""
    return f'''<article class="game-card arcade-card{featured_class}" data-tags="{escape(tags)}" data-stage="{escape(stage)}" data-category="{escape(game.get("category", ""))}">
  {art(game["thumbnail"], prefix, "(min-width: 64rem) 30vw, 94vw")}
  <div class="card-copy">
    <p class="eyebrow status">{escape(game["status"])} · {escape(game["category"])}</p>
    <h3><a href="{escape(route)}">{escape(game["title"])}</a></h3>
    <p class="tagline">{escape(game["tagline"])}</p>
    <p>{escape(game["short_description"])}</p>
    <span class="card-arrow" aria-hidden="true">↗</span>
  </div>
</article>'''


def home_showcase(games, featured):
    cards = "".join(game_card(game, "", featured=game["id"] == featured["id"]) for game in games)
    return f'''<section class="arcade-home" aria-labelledby="arcade-home-title">
  <div class="shell section">
    <div class="arcade-intro">
      <div>
        <p class="eyebrow">The arcade division</p>
        <h2 id="arcade-home-title">Boredom Slayers</h2>
        <p class="arcade-tagline">Kill boredom. Not time.</p>
        {arcade_intro()}
        <a class="button" href="arcade/">Explore the Arcade <span aria-hidden="true">↗</span></a>
      </div>
      {pillars()}
    </div>
    <div class="arcade-grid">{cards}</div>
  </div>
</section>'''


def json_ld(payload) -> str:
    return '<script type="application/ld+json">' + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "</script>"


def page(route, title, description, social_image, body, home, extra_head="", body_class="arcade-page"):
    prefix = prefix_for(route)
    url = ORIGIN + route
    header = re.search(r"<header .*?</header>", home, re.S)[0]
    footer = re.search(r"<footer .*?</footer>", home, re.S)[0]

    def rebase(match):
        path = match[2]
        if path.startswith(("http://", "https://", "mailto:", "#", "/")):
            return match[0]
        return f'{match[1]}="{prefix}{"" if path == "./" else path}"'

    header = re.sub(r'(href|src)="([^"]+)"', rebase, header).replace(' aria-current="page"', "")
    current = "page" if route == "arcade/" else "location"
    header = header.replace(f'href="{prefix}arcade/"', f'href="{prefix}arcade/" aria-current="{current}"')
    if route == "chainfall/":
        header = header.replace(f'href="{prefix}chainfall/"', f'href="{prefix}chainfall/" aria-current="page"')
        header = header.replace(f'href="{prefix}arcade/" aria-current="location"', f'href="{prefix}arcade/"')
    footer = re.sub(r'(href|src)="([^"]+)"', rebase, footer)
    title = escape(title)
    description = escape(description)
    image_url = ORIGIN + social_image
    document = f'''<!doctype html>
<html lang="en-AU">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="theme-color" content="#101013">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Varnwake Studios">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{escape(image_url)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{escape(image_url)}">
<link rel="icon" href="{prefix}assets/emblem.svg" type="image/svg+xml">
<link rel="stylesheet" href="{prefix}assets/site.css">
<link rel="stylesheet" href="{prefix}assets/arcade.css">
{extra_head}</head>
<body class="{body_class}">
<!-- Generated by scripts/build-arcade.py -->
<a class="skip" href="#main">Skip to content</a>
{header}
<main id="main">
{body}
</main>
{footer}
</body>
</html>
'''
    return "".join(line.rstrip() + "\n" for line in document.splitlines())


def tester_href(config, route):
    url = (config.get("tester_optin_url") or "").strip()
    if url:
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname:
            return url, True
        raise ValueError("tester_optin_url must be empty or an HTTPS URL")
    email = config.get("tester_contact_email") or "varnwakestudios@gmail.com"
    return f"mailto:{email}?subject=Android%20tester%20registration", False


def tester_section(config, route, games):
    href, external = tester_href(config, route)
    rel = ' target="_blank" rel="noopener noreferrer"' if external else ""
    privacy = href_from(route, "chainfall/privacy")
    support = href_from(route, "support/")
    chips = "".join(
        f'<span>{escape(game["title"])} <em>({escape(game["status"])})</em></span>' for game in games
    )
    action = "Open the tester form" if external else "Email the studio to register"
    return f'''<section id="android-beta-signup" class="bs-beta-section" aria-labelledby="bs-beta-heading">
  <div class="shell bs-beta-inner">
    <div class="bs-beta-copy">
      <p class="eyebrow bs-beta-eyebrow">Android testing · Boredom Slayers</p>
      <h2 id="bs-beta-heading">Help us slay boredom before launch.</h2>
      <p class="bs-beta-lead">We're recruiting Android players to test Boredom Slayers games before public release. Chainfall is in Google Play internal testing. Multiply Mayhem, Shred Everything and Dig to Hell are preparing for commercial release. None of these titles is publicly available yet.</p>
      <ul class="bs-beta-list">
        <li><strong>Chainfall first:</strong> Internal testing is live for the twin-stick starfighter ricochet roguelite.</li>
        <li><strong>The next three titles:</strong> Register interest for Multiply Mayhem, Shred Everything and Dig to Hell as they prepare for release.</li>
        <li><strong>Private by design:</strong> Tester email addresses are never published on this website.</li>
      </ul>
    </div>
    <div class="bs-beta-card" role="region" aria-label="Android tester registration">
      <p class="bs-beta-badge">Android · Google Play testing</p>
      <h3>Join the Boredom Slayers tester crew</h3>
      <p class="bs-beta-note">Use the Google Play email address on your Android device so the studio can add you to the official tester list. This page does not collect or display tester emails.</p>
      <div class="bs-beta-games" aria-label="Games included in Android testing">{chips}</div>
      <a class="button bs-beta-cta" href="{escape(href)}"{rel}>{escape(action)} <span aria-hidden="true">↗</span></a>
      <p class="bs-beta-privacy">Used strictly for Google Play testing invites and optional feedback. <a href="{escape(privacy)}">Chainfall privacy policy</a> · <a href="{escape(support)}">Questions? Contact support</a></p>
    </div>
  </div>
</section>'''


def filter_bar():
    filters = (
        ("all", "All games"),
        ("internal-testing", "Internal testing"),
        ("preparing-release", "Preparing for release"),
        ("space-combat", "Space combat"),
        ("destruction", "Destruction"),
        ("drilling", "Drilling"),
        ("army-multiplier", "Army multiplier"),
    )
    controls = []
    for index, (value, label) in enumerate(filters):
        checked = " checked" if index == 0 else ""
        controls.append(
            f'<input class="filter-input" type="radio" name="arcade-filter" id="filter-{value}"{checked}>'
            f'<label for="filter-{value}">{escape(label)}</label>'
        )
    return "".join(controls)


def library(games, featured, config):
    cards = "".join(game_card(game, "../", featured=game["id"] == featured["id"]) for game in games)
    collection = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Boredom Slayers Arcade",
        "url": ORIGIN + "arcade/",
        "isPartOf": {"@type": "WebSite", "name": "Varnwake Studios", "url": ORIGIN},
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": index,
                    "url": ORIGIN + game_route(game),
                    "name": game["title"],
                }
                for index, game in enumerate(games, start=1)
            ],
        },
    }
    body = f'''<section class="arcade-hero">
  <div class="shell arcade-hero-inner">
    <div>
      <p class="eyebrow">The arcade division of Varnwake Studios</p>
      <h1>Boredom<br>Slayers</h1>
      <p class="arcade-tagline">Kill boredom. Not time.</p>
      <p>Life is boring sometimes. We fix that.</p>
      <a class="button" href="#library">Browse the arcade <span aria-hidden="true">↓</span></a>
    </div>
    <div class="arcade-hero-art">{image(featured["hero"], "../", "(min-width: 48rem) 62vw, 94vw", True)}<span class="art-label">{escape(featured["hero"].get("credit", ""))}</span></div>
  </div>
</section>
<section class="shell section arcade-intro">
  <div>
    <p class="eyebrow">Our approach</p>
    <h2>Short arcade games.<br>Premium visual presentation.</h2>
    {arcade_intro()}
  </div>
  {pillars()}
</section>
<section id="library" class="arcade-library">
  <div class="shell section">
    <h2>The arcade library</h2>
    <div class="arcade-filters" role="radiogroup" aria-label="Filter the arcade library">
    {filter_bar()}
    <div class="arcade-grid">{cards}</div>
    </div>
  </div>
</section>
{tester_section(config, "arcade/", games)}'''
    return body, json_ld(collection)


def media(game, prefix):
    screenshots = "".join(
        f'<figure>{image(item, prefix, "(min-width: 48rem) 30vw, 94vw")}<figcaption>{escape(item["alt"])}</figcaption></figure>'
        for item in game.get("screenshots") or []
    )
    trailer = game.get("trailer")
    video = ""
    if trailer:
        captions = (
            f'<track kind="captions" src="{escape(prefix + trailer["captions"])}" srclang="en" label="English">'
            if trailer.get("captions")
            else ""
        )
        poster = f' poster="{escape(prefix + trailer["poster"])}"' if trailer.get("poster") else ""
        video = (
            f'<video controls playsinline preload="none"{poster}>'
            f'<source src="{escape(prefix + trailer["src"])}" type="video/mp4">{captions}</video>'
        )
    content = video + (f'<div class="arcade-media-grid">{screenshots}</div>' if screenshots else "")
    return content or "<p>Gameplay screenshots and a trailer will be added when approved captures are available.</p>"


def platform_links(game, route, config):
    links = []
    for platform, label in (("android", "Google Play"), ("ios", "App Store"), ("browser", "Play in browser")):
        release = game["platforms"][platform]
        if not release["available"]:
            continue
        url = release["url"] or ""
        parsed = urlsplit(url)
        hosts = {"android": "play.google.com", "ios": "apps.apple.com"}
        valid = (url.startswith("/") and not url.startswith("//") and not parsed.netloc) or (
            parsed.scheme == "https" and bool(parsed.hostname)
        )
        if not valid or (platform in hosts and parsed.hostname != hosts[platform]):
            raise ValueError(f'{game["id"]}: invalid {platform} release URL')
        links.append(f'<a class="button" href="{escape(url)}">{label} <span aria-hidden="true">↗</span></a>')
    optin = game.get("tester_optin") or {}
    if not links and optin.get("enabled"):
        target = optin.get("url") or "#android-beta-signup"
        if target.startswith("#") or target.startswith("../#"):
            href = "#android-beta-signup"
        else:
            href = href_from(route, target)
        links.append(f'<a class="button" href="{escape(href)}">{escape(optin.get("label", "Join Android testing"))} <span aria-hidden="true">↓</span></a>')
        if optin.get("note"):
            links.append(f'<p class="tester-note">{escape(optin["note"])}</p>')
    return f'<div class="hero-actions">{"".join(links)}</div>' if links else ""


def related_strip(game, games, route):
    lookup = {item["slug"]: item for item in games}
    related = [lookup[slug] for slug in game.get("cross_promo_slugs", []) if slug in lookup][:3]
    if not related:
        related = [item for item in games if item["slug"] != game["slug"]][:3]
    prefix = prefix_for(route)
    cards = "".join(game_card(item, prefix) for item in related)
    return f'''<section class="arcade-related" aria-labelledby="related-title">
  <div class="shell section">
    <h2 id="related-title">More from Boredom Slayers</h2>
    <div class="arcade-grid">{cards}</div>
  </div>
</section>'''


def game_schema(game, route):
    url = ORIGIN + route
    video = {
        "@context": "https://schema.org",
        "@type": "VideoGame",
        "name": game["title"],
        "alternateName": game.get("seo_title", game["title"]).split("|")[0].strip(),
        "description": game["short_description"],
        "genre": game.get("genre", ["Arcade"]),
        "keywords": game.get("keywords", game["title"]),
        "operatingSystem": "Android",
        "applicationCategory": "Game",
        "playMode": "SinglePlayer",
        "url": url,
        "image": ORIGIN + game["social_image"],
        "author": {"@type": "Organization", "name": "Varnwake Studios", "url": ORIGIN},
        "publisher": {"@type": "Organization", "name": "Varnwake Studios (Boredom Slayers)", "url": ORIGIN + "arcade/"},
    }
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": ORIGIN},
            {"@type": "ListItem", "position": 2, "name": "Boredom Slayers", "item": ORIGIN + "arcade/"},
            {"@type": "ListItem", "position": 3, "name": game["title"], "item": url},
        ],
    }
    if route == "chainfall/":
        crumbs["itemListElement"] = [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": ORIGIN},
            {"@type": "ListItem", "position": 2, "name": "Chainfall", "item": url},
        ]
    return json_ld(video) + "\n" + json_ld(crumbs)


def detail(game, games, config):
    route = game_route(game)
    prefix = prefix_for(route)
    paragraphs = "".join(f"<p>{escape(text)}</p>" for text in game["description"])
    targets = "".join(
        f"<article><h3>{escape(title)}</h3><p>{escape(text)}</p></article>"
        for title, text in game["development_targets"]
    )
    modes = ""
    if game.get("modes"):
        mode_cards = "".join(
            f"<article><h3>{escape(title)}</h3><p>{escape(text)}</p></article>" for title, text in game["modes"]
        )
        modes = f'<h2 class="arcade-target-heading">Game modes</h2><div class="features arcade-targets">{mode_cards}</div>'
    logo = image(game["logo"], prefix, "16rem", True) if game.get("logo") else ""
    privacy = game.get("privacy") or {"url": "legal/", "label": "Privacy and legal"}
    support = game.get("support") or {"url": "support/", "label": "Studio support"}
    back = href_from(route, "arcade/")
    body = f'''<section class="arcade-hero">
  <div class="shell arcade-hero-inner">
    <div>
      <a class="text-link arcade-back" href="{escape(back)}">← Boredom Slayers</a>
      <p class="eyebrow status">{escape(game["status"])} · {escape(game["category"])}</p>
      {logo}
      <h1>{escape(game["title"])}</h1>
      <p class="arcade-tagline">{escape(game["tagline"])}</p>
      <p>{escape(game["short_description"])}</p>
      {platform_links(game, route, config)}
    </div>
    <div class="arcade-hero-art">{image(game["hero"], prefix, "(min-width: 48rem) 62vw, 94vw", True)}<span class="art-label">{escape(game["hero"].get("credit", ""))}</span></div>
  </div>
</section>
<section class="shell section">
  <div class="prose"><h2>{escape(game["description_heading"])}</h2>{paragraphs}</div>
  <h2 class="arcade-target-heading">{escape(game.get("highlights_heading", "Key features"))}</h2>
  <div class="features arcade-targets">{targets}</div>
  {modes}
</section>
<section id="media" class="arcade-library">
  <div class="shell section">
    <h2>Gameplay media</h2>
    {media(game, prefix)}
    <p class="game-links"><a class="text-link" href="{escape(href_from(route, privacy["url"]))}">{escape(privacy["label"])} <span aria-hidden="true">↗</span></a>
    <a class="text-link" href="{escape(href_from(route, support["url"]))}">{escape(support["label"])} <span aria-hidden="true">↗</span></a></p>
  </div>
</section>
{tester_section(config, route, games) if (game.get("tester_optin") or {}).get("enabled") else ""}
{related_strip(game, games, route)}'''
    return body, game_schema(game, route)


def validate(games):
    slugs = [game["slug"] for game in games]
    ids = [game["id"] for game in games]
    routes = [game_route(game) for game in games]
    if len(set(slugs)) != len(games) or len(set(ids)) != len(games) or len(set(routes)) != len(games):
        raise ValueError("Each game needs a unique ID, slug and route")
    if any(not SLUG_RE.fullmatch(slug) for slug in slugs):
        raise ValueError("Each slug must be unique lowercase URL text")
    featured = [game for game in games if game.get("featured")]
    if len(featured) > 1:
        raise ValueError("Only one catalogue entry may be marked featured")


def featured_game(games):
    featured = next((game for game in games if game.get("featured")), None)
    return featured or games[0]


def orphan_routes(games):
    active = {game["slug"] for game in games if not game.get("route_override")}
    arcade = ROOT / "arcade"
    if not arcade.exists():
        return []
    found = []
    for path in sorted(arcade.glob("*/index.html")):
        slug = path.parent.name
        if slug not in active:
            found.append(path.parent)
    return found


def write_sitemap(games, lastmod):
    content = SITEMAP.read_text()
    if "<!-- arcade:start -->" not in content:
        content = content.replace(
            "</urlset>",
            "  <!-- arcade:start -->\n  <!-- arcade:end -->\n</urlset>",
        )
    urls = []
    for path in ["arcade/", *(game_route(game) for game in games if game_route(game).startswith("arcade/"))]:
        urls.append(f"  <url><loc>{ORIGIN}{path}</loc><lastmod>{lastmod}</lastmod></url>\n")
    updated = re.sub(
        r"(?<=<!-- arcade:start -->\n).*?(?=  <!-- arcade:end -->)",
        lambda _: "".join(urls),
        content,
        flags=re.S,
    )
    if "https://varnwake.com/press/" not in updated:
        updated = updated.replace(
            "  <!-- arcade:start -->",
            "  <url><loc>https://varnwake.com/press/</loc></url>\n  <!-- arcade:start -->",
        )
    if "https://varnwake.com/chainfall/privacy" not in updated:
        raise ValueError("Refusing to write a sitemap that drops /chainfall/privacy")
    SITEMAP.write_text(updated)


def render(games, config, home):
    games = sorted(games, key=lambda game: (game.get("order", 999), game["slug"]))
    validate(games)
    featured = featured_game(games)
    home = re.sub(
        r"(<!-- arcade:showcase:start -->\n).*?(<!-- arcade:showcase:end -->)",
        lambda match: match.group(1) + home_showcase(games, featured) + "\n" + match.group(2),
        home,
        flags=re.S,
    )
    library_body, library_ld = library(games, featured, config)
    pages = {
        ROOT / "arcade/index.html": page(
            "arcade/",
            "Boredom Slayers Arcade | Varnwake Studios",
            "Short arcade games for life's slow moments. Explore Chainfall, Multiply Mayhem, Shred Everything and Dig to Hell from Boredom Slayers by Varnwake Studios.",
            "assets/arcade-social-1200x630.jpg",
            library_body,
            home,
            extra_head=library_ld + "\n",
        )
    }
    for game in games:
        route = game_route(game)
        body, extra = detail(game, games, config)
        target = ROOT / route / "index.html"
        pages[target] = page(
            route,
            game.get("seo_title") or f'{game["title"]} | Boredom Slayers',
            game["short_description"],
            game["social_image"],
            body,
            home,
            extra_head=extra + "\n",
            body_class="arcade-page game-page",
        )
    return home, pages


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate and report orphan routes without writing")
    parser.add_argument("--prune", action="store_true", help="Remove orphaned arcade/<slug>/ directories")
    parser.add_argument("--catalogue", default=str(CATALOGUE), help="Catalogue JSON path")
    args = parser.parse_args(argv)

    games = load_json(Path(args.catalogue))
    config = load_json(CONFIG)
    home = HOME.read_text()
    rendered_home, pages = render(games, config, home)
    orphans = orphan_routes(games)
    if orphans:
        print("Orphan arcade routes:", ", ".join(str(path.relative_to(ROOT)) for path in orphans), file=sys.stderr)
        if args.prune and not args.check:
            for path in orphans:
                for child in sorted(path.rglob("*"), reverse=True):
                    if child.is_file():
                        child.unlink()
                    elif child.is_dir():
                        child.rmdir()
                path.rmdir()
            print("Pruned orphan routes")
        elif not args.check:
            print("Re-run with --prune to remove orphaned generated routes.", file=sys.stderr)
    if args.check:
        print(f"Catalogue valid: {len(games)} games; featured fallback is {featured_game(sorted(games, key=lambda g: (g.get('order', 999), g['slug'])))['slug']}")
        return 0

    HOME.write_text(rendered_home)
    for path, content in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    write_sitemap(games, config.get("generated_on", "2026-12-26"))
    print(f"Wrote {len(pages)} generated pages for {len(games)} games")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
