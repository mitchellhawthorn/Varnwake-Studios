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
SLUG_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FILTER_ID_RE = re.compile(r"[^a-z0-9-]+")
STAGE_LABELS = {
    "internal-testing": "Internal testing",
    "closed-testing": "Closed testing",
    "in-development": "In development",
    "preparing-release": "Preparing for release",
    "coming-soon": "Coming soon",
    "available": "Available",
}
GENERIC_TAGS = {"arcade", "offline", "android-testing", "humour", "satisfying", "runner", "roguelite", "ricochet", "progression", "risk-reward"}
PROTECTED_ROUTES = {
    "",
    "/",
    "about",
    "about/",
    "support",
    "support/",
    "legal",
    "legal/",
    "afterbell",
    "afterbell/",
    "press",
    "press/",
    "testers",
    "testers/",
    "assets",
    "assets/",
    "app-ads.txt",
    "robots.txt",
    "CNAME",
    "sitemap.xml",
    "index.html",
    "404.html",
}
MANUAL_FILENAMES = {
    "privacy.html",
    "app-ads.txt",
    "robots.txt",
    "CNAME",
    "sitemap.xml",
}
PILLARS = (
    ("Effortlessly simple", "Pick it up in seconds and get straight to the good part."),
    ("Visually captivating", "Distinctive worlds, satisfying animation and effects worth watching."),
    ("Ridiculously fun", "Short rounds that make it hard to stop at one."),
)


class Site:
    def __init__(self, root: Path):
        self.root = root
        self.home = root / "index.html"
        self.games_json = root / "arcade/games.json"
        self.catalogue_json = root / "arcade/catalogue.json"
        self.config = root / "arcade/site-config.json"
        self.sitemap = root / "sitemap.xml"
        self.manifest = root / "arcade/generated-manifest.json"


def load_json(path: Path):
    return json.loads(path.read_text())


def default_catalogue_path(site: Site) -> Path:
    return site.games_json if site.games_json.exists() else site.catalogue_json


def load_games(path: Path) -> list[dict]:
    data = load_json(path)
    if isinstance(data, dict):
        games = data.get("games", [])
    else:
        games = data
    if not isinstance(games, list):
        raise ValueError("Catalogue must be a list of games or an object with a games list")
    return [normalise_game(game) for game in games]


def first_value(game: dict, *keys, default=None):
    for key in keys:
        if key in game and game[key] not in (None, ""):
            return game[key]
    return default


def normalise_game(game: dict) -> dict:
    item = dict(game)
    override = first_value(item, "route_override", "routeOverride")
    item["route_override"] = override
    item["privacy"] = item.get("privacy") or {}
    item["tester_optin"] = item.get("tester_optin") or item.get("testerOptin") or {}
    item["play_optin_url"] = first_value(item, "play_optin_url", "playOptInUrl", default="") or ""
    item["play_install_url"] = first_value(item, "play_install_url", "playInstallUrl", default="") or ""
    return item


EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
TESTER_EXPECTATIONS = (
    "18+ eligibility applies to all Boredom Slayers closed tests. "
    "Chainfall and Dig to Hell are live Android closed tests. "
    "Lootaroo, Shred Everything and Multiply Mayhem are coming soon. "
    "Multiply Mayhem remains rated 13+ on the Play Store. "
    "Join the shared Google Group. The form registers interest. Joining the group alone is not an opt-in. "
    "Use the same Google account to opt in for each open game and install it from Google Play. "
    "For the 14-day closed test, stay opted in for at least 14 days, play and send feedback. "
    "These titles are not publicly available on the Play Store yet."
)
CHAINFALL_INTERNAL_NOTE = (
    "If you are currently in the Chainfall internal test, leave the internal test first before opting in."
)
TESTER_FORM_LABEL = "Open the official Android tester registration form"


def config_form_url(config: dict) -> str:
    return (config.get("testerFormUrl") or config.get("tester_optin_url") or "").strip()


def config_group_email(config: dict) -> str:
    return (config.get("testerGroupEmail") or config.get("tester_group_email") or "").strip()


def tester_cta_attrs(href: str, external: bool) -> str:
    if external:
        return (
            f' href="{escape(href)}" target="_blank" rel="noopener noreferrer"'
            f' aria-label="{escape(TESTER_FORM_LABEL)} (opens in a new tab)"'
        )
    return f' href="{escape(href)}" aria-label="Register for Android testing"'


def normalise_route(value: str) -> str:
    route = (value or "").strip()
    if route.startswith("/"):
        route = route[1:]
    if route and not route.endswith("/") and "." not in Path(route).name:
        route += "/"
    return route


def game_route(game: dict) -> str:
    override = game.get("route_override")
    if override:
        return normalise_route(str(override))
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


def stage_label(game: dict) -> str:
    stage = game.get("release_stage") or ""
    return STAGE_LABELS.get(stage, game.get("status") or stage or "In development")


def stage_sentence(game: dict) -> str:
    title = game["title"]
    stage = game.get("release_stage")
    if stage == "available":
        return f"{title} is publicly available"
    if stage == "closed-testing":
        return f"{title} is in the live Android closed test"
    if stage == "internal-testing":
        return f"{title} is in Google Play internal testing"
    if (game.get("status") or "") == "Upcoming closed test":
        return f"{title} has an upcoming closed test"
    if stage == "coming-soon" and game["id"] == "lootaroo":
        return "Lootaroo is coming soon. No opt-in yet"
    if stage == "coming-soon":
        return f"{title} is coming soon to Android"
    if stage in {"in-development", "preparing-release"}:
        return f"{title} is preparing for commercial release"
    return f"{title} is {game.get('status') or stage_label(game)}"


def announcement_list(games: list[dict]) -> str:
    if not games:
        return "<p>No arcade titles are listed yet.</p>"
    items = "".join(
        f"<li><strong>{escape(game['title'])}</strong> · {escape(game.get('status') or stage_label(game))}</li>"
        for game in games
    )
    return f'<ul class="arcade-announcements">{items}</ul>'


def tester_lead(games: list[dict]) -> str:
    if not games:
        return "Android tester registration will open when arcade titles are listed. Tester email addresses are never published on this website."
    sentences = ". ".join(stage_sentence(game) for game in games) + "."
    unpublished = [game for game in games if game.get("release_stage") != "available"]
    suffix = " None of these titles is publicly available yet." if unpublished and len(unpublished) == len(games) else ""
    return (
        "We're recruiting Android players to test Boredom Slayers games. "
        + sentences
        + suffix
        + " Tester email addresses are never published on this website."
    )


def game_card(game, prefix, featured=False):
    route = prefix + game_route(game)
    tags = " ".join(game.get("tags", []))
    stage = game.get("release_stage", "")
    featured_class = " is-featured" if featured else ""
    return f'''<article class="game-card arcade-card{featured_class}" data-tags="{escape(tags)}" data-stage="{escape(stage)}" data-category="{escape(game.get("category", ""))}">
  {art(game["thumbnail"], prefix, "(min-width: 64rem) 30vw, 94vw")}
  <div class="card-copy">
    <p class="eyebrow status">{escape(game.get("status") or stage_label(game))} · {escape(game["category"])}</p>
    <h3><a href="{escape(route)}">{escape(game["title"])}</a></h3>
    <p class="tagline">{escape(game["tagline"])}</p>
    <p>{escape(game["short_description"])}</p>
    <span class="card-arrow" aria-hidden="true">↗</span>
  </div>
</article>'''


def home_tester_callout(games, config):
    href, external = tester_href(config)
    target = href if external else "#android-beta-signup"
    action = "Open the tester form" if external else "Register for Android testing"
    return f'''<section class="home-tester-callout" aria-labelledby="home-tester-title">
  <div class="shell home-tester-inner">
    <div>
      <p class="eyebrow">Android testing</p>
      <h2 id="home-tester-title">Register for Android testing</h2>
      <p>{escape(tester_lead(games))}</p>
      <p class="tester-expectations">{escape(TESTER_EXPECTATIONS)} {escape(CHAINFALL_INTERNAL_NOTE)}</p>
      <p class="tester-expectations">{tester_group_html(config)} <a href="/testers/">See the four tester steps</a></p>
    </div>
    <a class="button"{tester_cta_attrs(target, external)}>{escape(action)} <span aria-hidden="true">↗</span></a>
  </div>
</section>'''


def home_showcase(games, featured):
    if not games:
        cards = '<p class="arcade-empty">The Boredom Slayers catalogue is being prepared. Check back for playable arcade titles.</p>'
    else:
        cards = '<div class="arcade-grid">' + "".join(
            game_card(game, "", featured=bool(featured) and game["id"] == featured["id"]) for game in games
        ) + "</div>"
    return f'''<section class="arcade-home" aria-labelledby="arcade-home-title">
  <div class="shell section">
    <div class="arcade-intro">
      <div>
        <p class="eyebrow">The arcade division</p>
        <h2 id="arcade-home-title">Boredom Slayers</h2>
        <p class="arcade-tagline">Kill boredom. Not time.</p>
        {arcade_intro()}
        {announcement_list(games)}
        <a class="button" href="arcade/">Explore the Arcade <span aria-hidden="true">↗</span></a>
      </div>
      {pillars()}
    </div>
    {cards}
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


def play_optin_href(game) -> str:
    play = ((game or {}).get("play_optin_url") or "").strip()
    if not play:
        return ""
    parsed = urlsplit(play)
    if parsed.scheme == "https" and parsed.hostname:
        return play
    raise ValueError(f'{(game or {}).get("id", "game")}: play_optin_url must be empty or an HTTPS URL')


def play_install_href(game) -> str:
    install = ((game or {}).get("play_install_url") or "").strip()
    if not install:
        return ""
    parsed = urlsplit(install)
    if parsed.scheme == "https" and parsed.hostname == "play.google.com":
        return install
    raise ValueError(f'{(game or {}).get("id", "game")}: play_install_url must be empty or an HTTPS Google Play URL')


def tester_href(config, game=None):
    if game:
        game_form = ((game.get("tester_optin") or {}).get("form_url") or "").strip()
        if game_form:
            parsed = urlsplit(game_form)
            if parsed.scheme == "https" and parsed.hostname:
                return game_form, True
            raise ValueError(f'{game.get("id", "game")}: tester form URL must be empty or an HTTPS URL')
        play_optin_href(game)
        play_install_href(game)
    url = config_form_url(config)
    if url:
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname:
            return url, True
        raise ValueError("testerFormUrl must be empty or an HTTPS URL")
    email = config.get("tester_contact_email") or "varnwakestudios@gmail.com"
    return f"mailto:{email}?subject=Android%20tester%20registration", False


def validate_tester_config(config: dict) -> None:
    url = config_form_url(config)
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("testerFormUrl must be empty or an HTTPS URL")
    group = config_group_email(config)
    if group and not EMAIL_RE.fullmatch(group):
        raise ValueError("testerGroupEmail must be empty or a valid email address")
    url = config_group_url(config)
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("testerGroupUrl must be empty or an HTTPS URL")


def config_group_url(config: dict) -> str:
    return (config.get("testerGroupUrl") or config.get("tester_group_url") or "").strip()


def tester_group_html(config: dict) -> str:
    group = config_group_email(config)
    url = config_group_url(config)
    if url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("testerGroupUrl must be empty or an HTTPS URL")
    privacy = "Member lists and tester emails stay private to group managers."
    if not group and not url:
        return (
            "Join the shared Boredom Slayers tester group. "
            + privacy
        )
    if url and group:
        return (
            "Join the shared Boredom Slayers tester group at "
            f'<a href="{escape(url)}">Join the Google Group</a> ({escape(group)}). {privacy}'
        )
    if url:
        return (
            "Join the shared Boredom Slayers tester group at "
            f'<a href="{escape(url)}">{escape(url)}</a>. {privacy}'
        )
    return (
        "Join the shared Boredom Slayers tester group "
        f"({escape(group)}). {privacy}"
    )


def tester_section(config, route, games):
    href, external = tester_href(config)
    support = href_from(route, "support/")
    chips = "".join(
        f'<span>{escape(game["title"])} <em>({escape(game.get("status") or stage_label(game))})</em></span>'
        for game in games
    ) or "<span>No titles listed yet</span>"
    privacy_links = []
    for game in games:
        privacy = game.get("privacy") or {}
        if privacy.get("url"):
            privacy_links.append(
                f'<a href="{escape(href_from(route, privacy["url"]))}">{escape(privacy.get("label") or game["title"] + " privacy")}</a>'
            )
    privacy_html = " · ".join(privacy_links) if privacy_links else f'<a href="{escape(href_from(route, "legal/"))}">Legal</a>'
    action = "Open the tester form" if external else "Email the studio to register"
    fallback = (
        "Use the Google Form to register your interest with the Google account you use for Play."
        if external
        else "The approved Google Form URL is not published yet. Email the studio with the Google Play address on your Android device."
    )
    return f'''<section id="android-beta-signup" class="bs-beta-section" aria-labelledby="bs-beta-heading">
  <div class="shell bs-beta-inner">
    <div class="bs-beta-copy">
      <p class="eyebrow bs-beta-eyebrow">Android testing · Boredom Slayers</p>
      <h2 id="bs-beta-heading">Help us slay boredom before launch.</h2>
      <p class="bs-beta-lead">{escape(tester_lead(games))}</p>
      <ul class="bs-beta-list">
        {"".join(f"<li><strong>{escape(game['title'])}:</strong> {escape(stage_sentence(game))}.</li>" for game in games)}
        <li><strong>What testing involves:</strong> {escape(TESTER_EXPECTATIONS)} {escape(CHAINFALL_INTERNAL_NOTE)}</li>
        <li><strong>Private by design:</strong> Tester email addresses are never published on this website. {tester_group_html(config)}</li>
      </ul>
    </div>
    <div class="bs-beta-card" role="region" aria-label="Android tester registration">
      <p class="bs-beta-badge">Android · Google Play testing</p>
      <h3>Join the Boredom Slayers tester crew</h3>
      <p class="bs-beta-note">{escape(fallback)} This page does not collect or display tester emails.</p>
      <div class="bs-beta-games" aria-label="Games included in Android testing">{chips}</div>
      <a class="button bs-beta-cta"{tester_cta_attrs(href, external)}>{escape(action)} <span aria-hidden="true">↗</span></a>
      <p><a class="text-link" href="{escape(href_from(route, 'testers/'))}">Tester steps, opt-in and installation links</a></p>
      {play_optin_links(games)}
      <p class="bs-beta-privacy">Used strictly for Google Play testing invites and optional feedback. {privacy_html} · <a href="{escape(support)}">Questions? Contact support</a></p>
    </div>
  </div>
</section>'''


def press_tester_callout(config, games):
    href, external = tester_href(config)
    action = "Open the tester form" if external else "Register for Android testing"
    target = href if external else "../#android-beta-signup"
    return f'''<section class="home-tester-callout" aria-labelledby="press-tester-title">
  <div class="shell home-tester-inner">
    <div>
      <p class="eyebrow">Android testing</p>
      <h2 id="press-tester-title">Register for Android testing</h2>
      <p>{escape(tester_lead(games))}</p>
      <p class="tester-expectations">{escape(TESTER_EXPECTATIONS)} {escape(CHAINFALL_INTERNAL_NOTE)}</p>
      <p class="tester-expectations">{tester_group_html(config)} <a href="/testers/">See the four tester steps</a></p>
    </div>
    <a class="button"{tester_cta_attrs(target, external)}>{escape(action)} <span aria-hidden="true">↗</span></a>
  </div>
</section>'''


def filter_id(value: str) -> str:
    return FILTER_ID_RE.sub("-", value.lower()).strip("-")


def catalogue_filters(games: list[dict]) -> list[tuple[str, str, str]]:
    filters = [("all", "All games", "all")]
    seen_stages = []
    for game in games:
        stage = game.get("release_stage")
        if stage and stage not in seen_stages:
            seen_stages.append(stage)
            filters.append((f"stage-{filter_id(stage)}", stage_label(game) if stage != "available" else "Available", f"stage:{stage}"))
    seen_tags = []
    for game in games:
        for tag in game.get("tags") or []:
            if tag in GENERIC_TAGS or tag in seen_tags:
                continue
            seen_tags.append(tag)
            filters.append((f"tag-{filter_id(tag)}", tag.replace("-", " ").title(), f"tag:{tag}"))
    return filters


def filter_bar(games: list[dict]) -> str:
    controls = []
    for index, (value, label, _) in enumerate(catalogue_filters(games)):
        checked = " checked" if index == 0 else ""
        controls.append(
            f'<input class="filter-input" type="radio" name="arcade-filter" id="filter-{value}"{checked}>'
            f'<label for="filter-{value}">{escape(label)}</label>'
        )
    return "".join(controls)


def filter_css(games: list[dict]) -> str:
    rules = [".filter-input:checked + label { background: var(--arcade-gold); color: var(--ink); border-color: var(--arcade-gold); }"]
    for value, _, kind in catalogue_filters(games):
        if kind == "all":
            continue
        if kind.startswith("stage:"):
            stage = kind.split(":", 1)[1]
            rules.append(
                f'#filter-{value}:checked ~ .arcade-grid .arcade-card:not([data-stage="{stage}"]) {{ display: none; }}'
            )
        elif kind.startswith("tag:"):
            tag = kind.split(":", 1)[1]
            rules.append(
                f'#filter-{value}:checked ~ .arcade-grid .arcade-card:not([data-tags~="{tag}"]) {{ display: none; }}'
            )
    return "<style>" + " ".join(rules) + "</style>\n"


def library(games, featured, config):
    if games and featured:
        cards = "".join(game_card(game, "../", featured=game["id"] == featured["id"]) for game in games)
        hero = (
            f'<div class="arcade-hero-art">{image(featured["hero"], "../", "(min-width: 48rem) 62vw, 94vw", True)}'
            f'<span class="art-label">{escape(featured["hero"].get("credit", ""))}</span></div>'
        )
        library_block = f'''<div class="arcade-filters" role="radiogroup" aria-label="Filter the arcade library">
    {filter_bar(games)}
    <div class="arcade-grid">{cards}</div>
    </div>'''
        titles = ", ".join(game["title"] for game in games)
        description = f"Short arcade games for life's slow moments. Explore {titles} from Boredom Slayers by Varnwake Studios."
    else:
        hero = ""
        library_block = '<p class="arcade-empty">The Boredom Slayers catalogue is being prepared. Check back for playable arcade titles.</p>'
        description = "Short arcade games for life's slow moments from Boredom Slayers by Varnwake Studios."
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
    {hero}
  </div>
</section>
<section class="shell section arcade-intro">
  <div>
    <p class="eyebrow">Our approach</p>
    <h2>Short arcade games.<br>Premium visual presentation.</h2>
    {arcade_intro()}
    {announcement_list(games)}
  </div>
  {pillars()}
</section>
<section id="library" class="arcade-library">
  <div class="shell section">
    <h2>The arcade library</h2>
    {library_block}
  </div>
</section>
{tester_section(config, "arcade/", games)}'''
    return body, json_ld(collection) + "\n" + (filter_css(games) if games else ""), description


def trailer_markup(game, prefix):
    trailer = game.get("trailer")
    if not trailer:
        return ""
    width = trailer.get("width", 406)
    height = trailer.get("height", 720)
    poster = trailer.get("poster")
    poster_attr = f' poster="{escape(prefix + poster)}"' if poster else ""
    label = trailer.get("aria_label") or f'{game["title"]} gameplay trailer'
    summary = trailer.get("summary") or game.get("short_description") or f'{game["title"]} gameplay trailer.'
    fallback_img = ""
    if poster:
        fallback_img = (
            f'<img src="{escape(prefix + poster)}" alt="{escape(label)}" width="{width}" height="{height}">'
        )
    captions = (
        f'<track kind="captions" src="{escape(prefix + trailer["captions"])}" srclang="en" label="English">'
        if trailer.get("captions")
        else ""
    )
    return f'''<figure class="trailer-player">
  <video controls playsinline muted preload="metadata"{poster_attr} width="{width}" height="{height}" aria-label="{escape(label)}">
    <source src="{escape(prefix + trailer["src"])}" type="video/mp4">{captions}
    {fallback_img}
  </video>
  <figcaption>
    <details>
      <summary>Gameplay summary</summary>
      <p>{escape(summary)}</p>
    </details>
  </figcaption>
</figure>'''


def media(game, prefix):
    screenshots = "".join(
        f'<figure>{image(item, prefix, "(min-width: 48rem) 30vw, 94vw")}<figcaption>{escape(item["alt"])}</figcaption></figure>'
        for item in game.get("screenshots") or []
    )
    video = trailer_markup(game, prefix)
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
        href, external = tester_href(config, game)
        if not external:
            href = "#android-beta-signup"
        arrow = "↗" if external else "↓"
        links.append(
            f'<a class="button"{tester_cta_attrs(href, external)}>{escape(optin.get("label", "Join Android testing"))} <span aria-hidden="true">{arrow}</span></a>'
        )
        play = play_optin_href(game)
        if play:
            links.append(
                f'<a class="button" href="{escape(play)}" target="_blank" rel="noopener noreferrer" '
                f'aria-label="Open the official {escape(game["title"])} Google Play closed-testing opt-in (opens in a new tab)">'
                f'Open Play opt-in <span aria-hidden="true">↗</span></a>'
            )
        install = play_install_href(game)
        if install:
            links.append(
                f'<a class="button" href="{escape(install)}" target="_blank" rel="noopener noreferrer">'
                f'Install {escape(game["title"])} from Play <span aria-hidden="true">↗</span></a>'
            )
        note = optin.get("note") or stage_sentence(game) + "."
        extra = f" {CHAINFALL_INTERNAL_NOTE}" if game.get("id") == "chainfall" else ""
        links.append(f'<p class="tester-note">{escape(note)} {escape(TESTER_EXPECTATIONS)}{escape(extra)}</p>')
    return f'<div class="hero-actions">{"".join(links)}</div>' if links else ""


def play_optin_links(games) -> str:
    items = []
    for game in games:
        play = play_optin_href(game)
        if play:
            items.append(
                f'<a class="text-link" href="{escape(play)}" target="_blank" rel="noopener noreferrer">'
                f'{escape(game["title"])} Google Play opt-in <span aria-hidden="true">↗</span></a>'
            )
    return f'<p class="bs-beta-privacy">{" · ".join(items)}</p>' if items else ""


def related_strip(game, games, route):
    lookup = {item["slug"]: item for item in games}
    related = [lookup[slug] for slug in game.get("cross_promo_slugs", []) if slug in lookup][:3]
    if not related:
        related = [item for item in games if item["slug"] != game["slug"]][:3]
    if not related:
        return ""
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
    if game["id"] == "lootaroo":
        video.pop("playMode")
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
      <p class="eyebrow status">{escape(game.get("status") or stage_label(game))} · {escape(game["category"])}</p>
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


def route_is_protected(route: str) -> bool:
    cleaned = route.strip().lstrip("/")
    if cleaned in PROTECTED_ROUTES or cleaned.rstrip("/") in PROTECTED_ROUTES:
        return True
    if cleaned.startswith("assets/") or cleaned.rstrip("/").endswith("/privacy") or cleaned.rstrip("/") == "privacy":
        return True
    return False


def validate_route_override(game: dict) -> None:
    override = game.get("route_override")
    if not override:
        return
    raw = str(override).strip()
    if raw.startswith(("http://", "https://", "mailto:")):
        raise ValueError(f'{game["id"]}: routeOverride must be a site-relative path')
    if ".." in Path(raw).parts or ".." in raw:
        raise ValueError(f'{game["id"]}: routeOverride cannot contain path traversal')
    if raw.startswith("/") and not raw.startswith("//"):
        # Root-relative site paths are allowed only after normalisation, but reject filesystem-absolute escapes.
        normalised = normalise_route(raw)
    elif raw.startswith("//") or raw.startswith("\\") or Path(raw).is_absolute():
        raise ValueError(f'{game["id"]}: routeOverride cannot be an absolute path')
    else:
        normalised = normalise_route(raw)
    if route_is_protected(normalised):
        raise ValueError(f'{game["id"]}: routeOverride collides with a protected route')
    resolved_root = Path("/tmp/route-root")
    candidate = (resolved_root / normalised).resolve()
    if resolved_root not in candidate.parents and candidate != resolved_root:
        raise ValueError(f'{game["id"]}: routeOverride escapes the site root')


def validate(games):
    if not games:
        return
    slugs = [game["slug"] for game in games]
    ids = [game["id"] for game in games]
    for game in games:
        validate_route_override(game)
        stage = game.get("release_stage")
        if stage and stage not in STAGE_LABELS:
            raise ValueError(f'{game["id"]}: unsupported release_stage {stage}')
    routes = [game_route(game) for game in games]
    if len(set(slugs)) != len(games) or len(set(ids)) != len(games) or len(set(routes)) != len(games):
        raise ValueError("Each game needs a unique ID, slug and route")
    if any(not SLUG_RE.fullmatch(slug) for slug in slugs):
        raise ValueError("Each slug must be unique lowercase URL text")
    featured = [game for game in games if game.get("featured")]
    if len(featured) > 1:
        raise ValueError("Only one catalogue entry may be marked featured")


def featured_game(games):
    if not games:
        return None
    featured = next((game for game in games if game.get("featured")), None)
    return featured or games[0]


def load_manifest(site: Site) -> list[str]:
    if not site.manifest.exists():
        return []
    data = load_json(site.manifest)
    return list(data.get("files") or [])


def is_manual_file(path: Path) -> bool:
    return path.name in MANUAL_FILENAMES or path.name.endswith("privacy.html")


def prune_stale(site: Site, current_files: list[str]) -> list[str]:
    previous = load_manifest(site)
    stale = [rel for rel in previous if rel not in current_files]
    removed = []
    for rel in stale:
        path = site.root / rel
        if not path.exists() or is_manual_file(path):
            continue
        if path.name != "index.html":
            continue
        path.unlink()
        removed.append(rel)
        parent = path.parent
        if parent != site.root and parent.exists() and not any(parent.iterdir()):
            parent.rmdir()
    return removed


def write_sitemap(site: Site, games, lastmod):
    content = site.sitemap.read_text()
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
    required = [
        "https://varnwake.com/press/",
        "https://varnwake.com/chainfall/privacy",
        "https://varnwake.com/multiply-mayhem/privacy",
        "https://varnwake.com/shred-everything/privacy",
        "https://varnwake.com/dig-to-hell/privacy",
    ]
    for needle in required:
        if needle not in updated:
            updated = updated.replace(
                "  <!-- arcade:start -->",
                f"  <url><loc>{needle}</loc></url>\n  <!-- arcade:start -->",
            )
    if "https://varnwake.com/chainfall/privacy" not in updated:
        raise ValueError("Refusing to write a sitemap that drops /chainfall/privacy")
    site.sitemap.write_text(updated)


def replace_marker(home: str, start: str, end: str, content: str) -> str:
    if start not in home or end not in home:
        return home
    return re.sub(
        rf"({re.escape(start)}\n).*?({re.escape(end)})",
        lambda match: match.group(1) + content + "\n" + match.group(2),
        home,
        flags=re.S,
    )


def render(site: Site, games, config, home):
    games = sorted(games, key=lambda game: (game.get("order", 999), game["slug"]))
    validate(games)
    validate_tester_config(config)
    featured = featured_game(games)
    home = replace_marker(home, "<!-- arcade:tester:start -->", "<!-- arcade:tester:end -->", home_tester_callout(games, config))
    home = replace_marker(home, "<!-- arcade:showcase:start -->", "<!-- arcade:showcase:end -->", home_showcase(games, featured))
    home = replace_marker(home, "<!-- arcade:signup:start -->", "<!-- arcade:signup:end -->", tester_section(config, "", games))
    library_body, library_head, description = library(games, featured, config)
    pages = {
        site.root / "arcade/index.html": page(
            "arcade/",
            "Boredom Slayers Arcade | Varnwake Studios",
            description,
            "assets/arcade-social-1200x630.jpg",
            library_body,
            home,
            extra_head=library_head,
        )
    }
    for game in games:
        route = game_route(game)
        body, extra = detail(game, games, config)
        target = site.root / route / "index.html"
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
    parser.add_argument("--check", action="store_true", help="Validate and report without writing")
    parser.add_argument("--prune", action="store_true", help="Remove stale generator-managed files recorded in the manifest")
    parser.add_argument("--catalogue", default="", help="Catalogue JSON path")
    parser.add_argument("--root", default=str(ROOT), help="Site root")
    args = parser.parse_args(argv)

    site = Site(Path(args.root).resolve())
    catalogue = Path(args.catalogue) if args.catalogue else default_catalogue_path(site)
    games = load_games(catalogue)
    config = load_json(site.config)
    home = site.home.read_text()
    rendered_home, pages = render(site, games, config, home)
    current_files = [str(path.relative_to(site.root)) for path in pages]
    if args.check:
        featured = featured_game(sorted(games, key=lambda g: (g.get("order", 999), g["slug"])))
        featured_slug = featured["slug"] if featured else "none"
        print(f"Catalogue valid: {len(games)} games; featured fallback is {featured_slug}")
        return 0

    site.home.write_text(rendered_home)
    for path, content in pages.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    press_path = site.root / "press/index.html"
    if press_path.exists():
        press = press_path.read_text()
        press = replace_marker(
            press,
            "<!-- arcade:press-tester:start -->",
            "<!-- arcade:press-tester:end -->",
            press_tester_callout(config, games),
        )
        press_path.write_text(press)
    write_sitemap(site, games, config.get("generated_on", "2026-12-26"))
    removed = prune_stale(site, current_files)
    if removed:
        print("Pruned generator-managed files:", ", ".join(removed))
    site.manifest.write_text(json.dumps({"files": current_files}, indent=2) + "\n")
    print(f"Wrote {len(pages)} generated pages for {len(games)} games")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
