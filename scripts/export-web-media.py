#!/usr/bin/env python3
"""Export web-optimised Boredom Slayers media from verified Launchpad store captures."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("LAUNCHPAD_STORE", "/agent/repos/Chainfall/tools/launchpad/store"))
PREVIEW = Path(os.environ.get("CHAINFALL_PREVIEW", "/agent/repos/Chainfall/docs/store/vanguard/chainfall-preview.mp4"))

GAMES = {
    "chainfall": {
        "hero": "phone-3.png",
        "card": "phone-1.png",
        "shots": [
            ("phone-1.png", "shot-01-prism-warden.webp"),
            ("phone-2.png", "shot-02-perfect-defence.webp"),
            ("phone-3.png", "shot-03-endless-fleet.webp"),
            ("phone-4.png", "shot-04-command.webp"),
        ],
        "hero_focus": 0.42,
        "card_focus": 0.84,
    },
    "multiply-mayhem": {
        "hero": "phone-1.jpg",
        "card": "phone-3.jpg",
        "shots": [
            ("phone-1.jpg", "shot-01-bridge.webp"),
            ("phone-3.jpg", "shot-03-t-rex.webp"),
            ("phone-5.jpg", "shot-05-ashwing.webp"),
        ],
        "hero_focus": 0.42,
        "card_focus": 0.40,
    },
    "shred-everything": {
        "hero": "phone-1.jpg",
        "card": "phone-4.jpg",
        "shots": [
            ("phone-1.jpg", "shot-01-colossus.webp"),
            ("phone-4.jpg", "shot-04-mega-shred.webp"),
            ("phone-2.jpg", "shot-02-road.webp"),
        ],
        "hero_focus": 0.72,
        "card_focus": 0.70,
    },
    "dig-to-hell": {
        "hero": "phone-1.jpg",
        "card": "phone-3.jpg",
        "shots": [
            ("phone-1.jpg", "shot-01-hellquake.webp"),
            ("phone-3.jpg", "shot-03-crystal-caverns.webp"),
            ("phone-2.jpg", "shot-02-descent.webp"),
        ],
        "hero_focus": 0.42,
        "card_focus": 0.48,
    },
}


def crop_ratio(image: Image.Image, focus: float, ratio: float) -> Image.Image:
    width, height = image.size
    crop_h = min(height, int(width / ratio))
    centre = int(height * focus)
    top = max(0, min(height - crop_h, centre - crop_h // 2))
    return image.crop((0, top, width, top + crop_h))


def save_webp(image: Image.Image, path: Path, size: tuple[int, int] | None = None, quality: int = 82) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = image.convert("RGB")
    if size:
        out = out.resize(size, Image.Resampling.LANCZOS)
    out.save(path, "WEBP", quality=quality, method=6)


def social_card(feature: Image.Image, dest: Path) -> None:
    canvas = Image.new("RGB", (1200, 630), (16, 16, 19))
    fitted = feature.convert("RGB")
    fitted.thumbnail((1200, 630), Image.Resampling.LANCZOS)
    x = (1200 - fitted.size[0]) // 2
    y = (630 - fitted.size[1]) // 2
    canvas.paste(fitted, (x, y))
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest, "JPEG", quality=86, optimize=True)


def export_game(slug: str, spec: dict) -> None:
    folder = SRC / slug
    dest = ROOT / "assets" / slug
    dest.mkdir(parents=True, exist_ok=True)
    hero_src = Image.open(folder / spec["hero"])
    card_src = Image.open(folder / spec["card"])
    feature = Image.open(folder / "feature.png")
    icon = Image.open(folder / "icon.png")
    hero = crop_ratio(hero_src, spec["hero_focus"], 3 / 2)
    card = crop_ratio(card_src, spec["card_focus"], 3 / 2)
    for width, height in ((640, 427), (960, 640), (1440, 960)):
        save_webp(hero, dest / f"hero-{width}.webp", (width, height))
    for width, height in ((640, 427), (960, 640)):
        save_webp(card, dest / f"card-{width}.webp", (width, height))
    social_card(feature, dest / "social-1200x630.jpg")
    save_webp(feature, dest / "feature.webp", quality=84)
    save_webp(icon, dest / "icon.webp", (512, 512), quality=86)
    for source_name, out_name in spec["shots"]:
        shot = Image.open(folder / source_name)
        save_webp(shot, dest / out_name, quality=80)
        save_webp(shot, dest / out_name.replace(".webp", "-720.webp"), (720, 1280), quality=78)


def export_preview() -> None:
    dest = ROOT / "assets/chainfall/chainfall-preview.mp4"
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(
        [
            "ffmpeg", "-y", "-i", str(PREVIEW),
            "-c:v", "libx264", "-crf", "26", "-preset", "medium",
            "-movflags", "+faststart", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k",
            str(dest),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def export_shared() -> None:
    collage = Image.new("RGB", (1200, 630), (16, 16, 19))
    tiles = [
        Image.open(ROOT / "assets/chainfall/hero-960.webp"),
        Image.open(ROOT / "assets/multiply-mayhem/hero-960.webp"),
        Image.open(ROOT / "assets/shred-everything/hero-960.webp"),
        Image.open(ROOT / "assets/dig-to-hell/hero-960.webp"),
    ]
    for index, tile in enumerate(tiles):
        thumb = tile.convert("RGB").resize((600, 315), Image.Resampling.LANCZOS)
        collage.paste(thumb, ((index % 2) * 600, (index // 2) * 315))
    collage.save(ROOT / "assets/arcade-social-1200x630.jpg", "JPEG", quality=86, optimize=True)
    studio = Image.open(ROOT / "assets/studio.jpg").convert("RGB")
    save_webp(studio, ROOT / "assets/studio.webp")
    for name in ("chainfall", "afterbell"):
        source = Image.open(ROOT / f"assets/{name}.jpg").convert("RGB")
        save_webp(source, ROOT / f"assets/{name}.webp")


def main() -> None:
    for slug, spec in GAMES.items():
        export_game(slug, spec)
    export_preview()
    export_shared()
    print("Exported web media for", ", ".join(GAMES))


if __name__ == "__main__":
    main()
