#!/usr/bin/env python3
"""Regression checks for the Boredom Slayers static site generator."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "scripts/build-arcade.py"
FORBIDDEN_AFTERBELL = "Prestigious flagship fantasy action RPG"
OFFICIAL_TESTER_FORM = (
    "https://docs.google.com/forms/d/e/1FAIpQLSdCuX5FF9PGOnP4brZdKUFKvss7uSXavwnsLIVbZmPCuW8E_w/viewform"
)
OFFICIAL_TESTER_GROUP = "boredom-slayers-android-testers@googlegroups.com"
PLACEHOLDER_TESTER_CTAS = (
    "Email the studio to register",
    "The approved Google Form URL is not published yet",
    "mailto:varnwakestudios@gmail.com?subject=Android%20tester%20registration",
)
TESTER_PAGES = (
    "index.html",
    "arcade/index.html",
    "press/index.html",
    "chainfall/index.html",
    "arcade/multiply-mayhem/index.html",
    "arcade/shred-everything/index.html",
    "arcade/dig-to-hell/index.html",
    "arcade/lootaroo/index.html",
)


def copy_site(destination: Path) -> None:
    ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")
    shutil.copytree(ROOT, destination, ignore=ignore, dirs_exist_ok=True)


def run_build(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["python3", str(site / "scripts/build-arcade.py"), "--root", str(site), *extra],
        check=False,
        capture_output=True,
        text=True,
    )


def digest_generated(site: Path) -> str:
    hasher = hashlib.sha256()
    files = [
        "index.html",
        "arcade/index.html",
        "chainfall/index.html",
        "arcade/multiply-mayhem/index.html",
        "arcade/shred-everything/index.html",
        "arcade/dig-to-hell/index.html",
        "arcade/lootaroo/index.html",
        "sitemap.xml",
    ]
    for relative in files:
        hasher.update(relative.encode())
        hasher.update((site / relative).read_bytes())
    return hasher.hexdigest()


class SiteRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.site = Path(self.temp.name) / "site"
        copy_site(self.site)

    def tearDown(self):
        self.temp.cleanup()

    def load_games(self):
        return json.loads((self.site / "arcade/games.json").read_text())

    def save_games(self, payload):
        (self.site / "arcade/games.json").write_text(json.dumps(payload, indent=2) + "\n")

    def test_deterministic_build(self):
        first = run_build(self.site)
        self.assertEqual(first.returncode, 0, first.stderr)
        digest_one = digest_generated(self.site)
        second = run_build(self.site)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(digest_one, digest_generated(self.site))

    def test_empty_catalogue_fallback(self):
        self.save_games({"schema_version": "2.0", "games": []})
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        arcade = (self.site / "arcade/index.html").read_text()
        home = (self.site / "index.html").read_text()
        self.assertIn("catalogue is being prepared", arcade)
        self.assertIn("No arcade titles are listed yet.", home)
        self.assertTrue((self.site / "chainfall/privacy.html").exists())

    def test_unsafe_route_override_rejected(self):
        payload = self.load_games()
        payload["games"][1]["routeOverride"] = "../about/"
        payload["games"][1]["route_override"] = "../about/"
        self.save_games(payload)
        result = run_build(self.site, "--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("routeOverride", result.stderr + result.stdout)

        payload = self.load_games()
        payload["games"][1]["route_override"] = "/about/"
        self.save_games(payload)
        result = run_build(self.site, "--check")
        self.assertNotEqual(result.returncode, 0)

        payload = self.load_games()
        payload["games"][1]["route_override"] = "support/"
        self.save_games(payload)
        result = run_build(self.site, "--check")
        self.assertNotEqual(result.returncode, 0)

    def test_privacy_terms_and_compliance_preserved(self):
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        for relative in (
            "chainfall/privacy.html",
            "multiply-mayhem/privacy.html",
            "shred-everything/privacy.html",
            "dig-to-hell/privacy.html",
            "app-ads.txt",
            "robots.txt",
            "CNAME",
        ):
            self.assertTrue((self.site / relative).exists(), relative)
        sitemap = (self.site / "sitemap.xml").read_text()
        for needle in (
            "https://varnwake.com/chainfall/privacy",
            "https://varnwake.com/multiply-mayhem/privacy",
            "https://varnwake.com/shred-everything/privacy",
            "https://varnwake.com/dig-to-hell/privacy",
        ):
            self.assertIn(needle, sitemap)
        self.assertNotIn("https://varnwake.com/legal/terms", sitemap)
        self.assertFalse((self.site / "legal/terms.html").exists())
        for path in self.site.rglob("*.html"):
            html = path.read_text()
            self.assertNotIn("legal/terms", html, str(path.relative_to(self.site)))
        chainfall = (self.site / "chainfall/index.html").read_text()
        mayhem = (self.site / "arcade/multiply-mayhem/index.html").read_text()
        self.assertIn("chainfall/privacy", chainfall)
        self.assertIn("multiply-mayhem/privacy", mayhem)
        legal = (self.site / "legal/index.html").read_text()
        self.assertIn("/multiply-mayhem/privacy", legal)
        self.assertIn("/chainfall/privacy", legal)
        self.assertIn("pub-9880182105205228", (self.site / "app-ads.txt").read_text())

    def test_release_status_transitions(self):
        payload = self.load_games()
        chainfall = payload["games"][0]
        for stage, label in (
            ("internal-testing", "Internal testing"),
            ("closed-testing", "Closed testing"),
            ("available", "Available"),
        ):
            chainfall["release_stage"] = stage
            chainfall["status"] = f"{label} (Android)" if stage != "available" else "Available"
            self.save_games(payload)
            result = run_build(self.site)
            self.assertEqual(result.returncode, 0, result.stderr)
            page = (self.site / "chainfall/index.html").read_text()
            arcade = (self.site / "arcade/index.html").read_text()
            self.assertIn(chainfall["status"], page)
            self.assertIn(f'data-stage="{stage}"', arcade)
            self.assertIn(label if stage != "available" else "Available", arcade)

    def test_safe_pruning_spares_manual_privacy_files(self):
        first = run_build(self.site)
        self.assertEqual(first.returncode, 0, first.stderr)
        stale_dir = self.site / "arcade/legacy-title"
        stale_dir.mkdir(parents=True, exist_ok=True)
        generated = stale_dir / "index.html"
        privacy = stale_dir / "privacy.html"
        generated.write_text("<!-- Generated by scripts/build-arcade.py -->\n<p>stale</p>\n")
        privacy.write_text("<p>manual privacy</p>\n")
        manifest = json.loads((self.site / "arcade/generated-manifest.json").read_text())
        manifest["files"].append("arcade/legacy-title/index.html")
        (self.site / "arcade/generated-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(generated.exists())
        self.assertTrue(privacy.exists())
        self.assertEqual(privacy.read_text(), "<p>manual privacy</p>\n")
        self.assertTrue((self.site / "chainfall/privacy.html").exists())
        self.assertTrue((self.site / "multiply-mayhem/privacy.html").exists())

    def test_afterbell_copy_and_homepage_tester_cta(self):
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        home = (self.site / "index.html").read_text()
        self.assertNotIn(FORBIDDEN_AFTERBELL, home)
        self.assertIn("Our flagship fantasy action RPG.", home)
        self.assertIn("Register for Android testing", home)
        self.assertIn('id="android-beta-signup"', home)
        for path in self.site.rglob("*"):
            if path.suffix in {".html", ".json", ".md"}:
                self.assertNotIn(FORBIDDEN_AFTERBELL, path.read_text(errors="ignore"))

    def test_trailers_are_wired(self):
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        mayhem = (self.site / "arcade/multiply-mayhem/index.html").read_text()
        self.assertIn("assets/media/trailers/multiply-mayhem-preview.mp4", mayhem)
        self.assertIn('preload="metadata"', mayhem)
        self.assertIn("Gameplay summary", mayhem)
        self.assertIn("<video", mayhem)

    def test_official_tester_form_replaces_placeholder_ctas(self):
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.site / "arcade/site-config.json").read_text())
        self.assertEqual(config.get("testerFormUrl"), OFFICIAL_TESTER_FORM)
        self.assertEqual(config.get("testerGroupEmail"), OFFICIAL_TESTER_GROUP)
        games = self.load_games()["games"]
        for game in games:
            self.assertIn("play_optin_url", game)
            if game["id"] == "chainfall":
                self.assertEqual(
                    game.get("play_optin_url"),
                    "https://play.google.com/apps/testing/com.varnwake.chainfall",
                )
            elif game["id"] == "dig-to-hell":
                self.assertEqual(
                    game.get("play_optin_url"),
                    "https://play.google.com/apps/testing/com.varnwake.digtohell",
                )
                self.assertEqual(
                    game.get("play_install_url"),
                    "https://play.google.com/store/apps/details?id=com.varnwake.digtohell",
                )
            elif game["id"] == "lootaroo":
                self.assertEqual(
                    game.get("play_optin_url"),
                    "https://play.google.com/apps/testing/com.varnwake.lootaroo",
                )
                self.assertEqual(
                    game.get("play_install_url"),
                    "https://play.google.com/store/apps/details?id=com.varnwake.lootaroo",
                )
            else:
                self.assertEqual(game.get("play_optin_url"), "")
        for relative in TESTER_PAGES:
            html = (self.site / relative).read_text()
            self.assertIn(OFFICIAL_TESTER_FORM, html, relative)
            self.assertIn('target="_blank"', html, relative)
            self.assertIn('rel="noopener noreferrer"', html, relative)
            self.assertIn("14-day closed test", html, relative)
            self.assertIn("leave the internal test first before opting in", html, relative)
            self.assertIn('href="https://groups.google.com/g/boredom-slayers-android-testers"', html, relative)
            for placeholder in PLACEHOLDER_TESTER_CTAS:
                self.assertNotIn(placeholder, html, f"{relative} still has {placeholder}")
        home = (self.site / "index.html").read_text()
        self.assertIn(OFFICIAL_TESTER_GROUP, home)

    def test_live_compliance_and_closed_beta_facts(self):
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        for relative in (
            "chainfall/privacy.html",
            "shred-everything/privacy.html",
            "dig-to-hell/privacy.html",
            "multiply-mayhem/privacy.html",
            "lootaroo/privacy.html",
        ):
            self.assertEqual(
                (self.site / relative).read_bytes(),
                (ROOT / relative).read_bytes(),
                relative,
            )
        mayhem_privacy = (self.site / "multiply-mayhem/privacy.html").read_text()
        self.assertIn("another stampede", mayhem_privacy)
        self.assertIn("13 and over", mayhem_privacy)
        self.assertIn("sells nothing for real money", mayhem_privacy)
        chainfall = (self.site / "chainfall/index.html").read_text()
        home = (self.site / "index.html").read_text()
        self.assertIn("Android closed test live", chainfall)
        self.assertIn("18+ eligibility applies to all Boredom Slayers closed tests", home)
        self.assertIn("Chainfall, Dig to Hell and Lootaroo are live Android closed tests", home)
        self.assertIn("Member lists and tester emails stay private to group managers", home)
        self.assertNotIn("Open for 18+ Adult Testers", chainfall)
        self.assertIn("https://play.google.com/apps/testing/com.varnwake.chainfall", chainfall)
        dig = (self.site / "arcade/dig-to-hell/index.html").read_text()
        self.assertIn("https://play.google.com/apps/testing/com.varnwake.digtohell", dig)
        self.assertIn("https://play.google.com/store/apps/details?id=com.varnwake.digtohell", dig)
        self.assertNotIn("TO BE CONFIRMED BY MITCHELL", dig)
        lootaroo = (self.site / "arcade/lootaroo/index.html").read_text()
        self.assertIn("Android closed test live", lootaroo)
        self.assertIn("https://play.google.com/apps/testing/com.varnwake.lootaroo", lootaroo)
        self.assertIn("https://play.google.com/store/apps/details?id=com.varnwake.lootaroo", lootaroo)
        self.assertIn("free to play", lootaroo)
        self.assertIn("play offline without an account", lootaroo)
        self.assertIn("watch one for a bonus", lootaroo)
        self.assertIn("Remove Ads", lootaroo)
        self.assertIn("Starter Pack", lootaroo)
        self.assertNotIn("Coming soon. No opt-in yet.", lootaroo)
        self.assertNotIn("available now", lootaroo.lower())
        self.assertNotIn("out now", lootaroo.lower())
        self.assertIn("https://groups.google.com/g/boredom-slayers-android-testers", home)
        self.assertIn(OFFICIAL_TESTER_FORM, chainfall)
        self.assertNotIn("publicly available on Google Play", chainfall)
        mayhem = (self.site / "arcade/multiply-mayhem/index.html").read_text()
        self.assertIn("no in-app purchases", mayhem)
        self.assertIn("Optional rewarded ads", mayhem)
        self.assertIn("13 and over", mayhem)
        self.assertIn("Coming soon to Android", mayhem)
        self.assertNotIn("available now", mayhem.lower())
        afterbell = (self.site / "afterbell/index.html").read_text()
        self.assertIn("flagship fantasy action RPG", afterbell)
        self.assertNotIn("abandoned", afterbell.lower())
        self.assertNotIn("cancelled", afterbell.lower())
        self.assertTrue((self.site / "assets/chainfall/feature.webp").exists())
        self.assertTrue((self.site / "assets/multiply-mayhem/icon.webp").exists())
        self.assertTrue((self.site / "assets/shred-everything/icon.webp").exists())

    def test_testers_page_survives_build_and_keeps_join_flow(self):
        privacy_before = (self.site / "chainfall/privacy.html").read_bytes()
        result = run_build(self.site)
        self.assertEqual(result.returncode, 0, result.stderr)
        testers_path = self.site / "testers/index.html"
        self.assertTrue(testers_path.exists())
        html = testers_path.read_text()
        self.assertEqual((self.site / "chainfall/privacy.html").read_bytes(), privacy_before)
        for needle in (
            "https://groups.google.com/g/boredom-slayers-android-testers",
            "https://play.google.com/apps/testing/com.varnwake.chainfall",
            "https://play.google.com/store/apps/details?id=com.varnwake.chainfall",
            "https://play.google.com/apps/testing/com.varnwake.digtohell",
            "https://play.google.com/store/apps/details?id=com.varnwake.digtohell",
            "Opt in to Dig to Hell",
            "Install Dig to Hell from Play",
            "https://play.google.com/apps/testing/com.varnwake.lootaroo",
            "https://play.google.com/store/apps/details?id=com.varnwake.lootaroo",
            "Opt in to Lootaroo",
            "Install Lootaroo from Play",
            "Read the Lootaroo page",
            "same Google account",
            "Joining the group alone is not an opt-in",
            "Joining the group alone does not put you on a game",
            "at least 14 days",
            "test cards only",
            "nobody is charged",
            "If a real card shows, cancel and tell us",
            "free and voluntary",
            "Kill boredom. Not time.",
            "18+ eligibility applies to all Boredom Slayers closed tests",
            "Lootaroo",
            "Shred Everything",
            "Dig to Hell",
            "Multiply Mayhem",
            "Coming. No opt-in yet.",
            "varnwakestudios@gmail.com",
            "../support/",
            "assets/chainfall/shot-01-prism-warden-720.webp",
        ):
            self.assertIn(needle, html, needle)
        lowered = html.lower()
        for forbidden in (
            "docs.google.com/forms",
            "play.google.com/apps/testing/com.varnwake.multiplymayhem",
            "play.google.com/apps/testing/com.varnwake.shredeverything",
            "to be confirmed by mitchell",
            "cosmetic only",
            "no combat advantage",
            "no ads",
            "no purchases",
            "assets/chainfall.webp",
            "assets/chainfall.jpg",
            "assets/chainfall/hero-",
            "assets/chainfall/feature.webp",
            "<form",
            "google-analytics",
            "googletagmanager",
            "reward",
            "payment",
        ):
            self.assertNotIn(forbidden, lowered, forbidden)
        self.assertNotIn("testers needed", html.lower())
        self.assertNotIn("testers we have", html.lower())
        self.assertNotIn("Coming soon. No opt-in yet.", html)
        self.assertNotIn("13+", html.split("Lootaroo")[1][:400] if "Lootaroo" in html else "")
        sitemap = (self.site / "sitemap.xml").read_text()
        self.assertIn("https://varnwake.com/testers/", sitemap)
        for existing in (
            "https://varnwake.com/",
            "https://varnwake.com/chainfall/",
            "https://varnwake.com/afterbell/",
            "https://varnwake.com/about/",
            "https://varnwake.com/support/",
            "https://varnwake.com/legal/",
            "https://varnwake.com/chainfall/privacy",
            "https://varnwake.com/shred-everything/privacy",
            "https://varnwake.com/dig-to-hell/privacy",
            "https://varnwake.com/multiply-mayhem/privacy",
            "https://varnwake.com/press/",
        ):
            self.assertIn(existing, sitemap)
        home = (self.site / "index.html").read_text()
        self.assertIn('href="testers/"', home)
        support = (self.site / "support/index.html").read_text()
        self.assertIn('href="../testers/"', support)


if __name__ == "__main__":
    unittest.main()
