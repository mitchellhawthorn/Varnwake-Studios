# Varnwake Studios

Official Varnwake Studios website.

## Run locally

From the repository root, run `python3 -m http.server 3000`. Open
`http://localhost:3000/`. Pages uses `404.html` for arbitrary missing paths.
The 404 links and styles use host-root paths for the custom domain.

## Connect Cloudflare and GitHub Pages

1. In GitHub account **Settings → Pages → Add a domain**, enter
   `varnwake.com`. Add the exact TXT record GitHub supplies under
   Cloudflare **DNS → Records** using its full host name and value.
   Return to GitHub to verify the domain and keep the TXT record in place.
2. In the repository’s **Settings → Pages → Build and deployment**, select
   **Deploy from a branch**, choose **main** and **/(root)**, then save.
   Under **Custom domain**, confirm or enter `varnwake.com` and save it.
   Keep the repository's root `CNAME` file set to `varnwake.com`.
3. In Cloudflare **DNS → Records**, remove conflicting parking or legacy
   A, AAAA or CNAME records for the apex and `www`. Leave mail and verification
   records in place. Add these records with **Proxy status: DNS only** and
   **TTL: Auto**.

   | Type | Name | Content |
   | --- | --- | --- |
   | A | @ | 185.199.108.153 |
   | A | @ | 185.199.109.153 |
   | A | @ | 185.199.110.153 |
   | A | @ | 185.199.111.153 |
   | CNAME | www | mitchellhawthorn.github.io |

4. When the Pages DNS check passes and GitHub provisions its certificate,
   select **Enforce HTTPS**. Keep Cloudflare in DNS-only mode for this setup.
   Verify `https://varnwake.com/` loads, `https://www.varnwake.com/` redirects
   to the apex, and a missing route serves the branded 404 with HTTP 404.

[GitHub Pages custom domain documentation](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)

## Commercial launch inputs

- Supply an authorised public support channel, approved game terms where
  applicable, and the official Google Play listing URLs. Replace each disabled
  store button with a styled link to the verified listing and update its
  availability copy. Set the Play developer website to `https://varnwake.com/`
  once the site is verified.
- Review each game's privacy policy before publishing. Verify the responsible
  operator and contact, collection and sharing, purposes, third parties and
  advertising SDKs, purchase processing, retention and deletion, user rights,
  and applicable regional or age requirements. Align final policies with each
  game's Play Console Data safety disclosures.
- Put the authorised AdMob seller records in `app-ads.txt`. Verify
  `https://varnwake.com/app-ads.txt` serves the records and confirm the crawl
  status in AdMob.
- Replace the gallery placeholders with approved gameplay captures using
  descriptive alt text, intrinsic dimensions and lazy loading. Replace each
  trailer panel with a native video with controls, `preload="none"`, a verified
  poster and captions where applicable. Keep game concept artwork labeled
  wherever it appears.

## Boredom Slayers catalogue

Edit `arcade/games.json` and `arcade/site-config.json`, then run
`python3 scripts/build-arcade.py` from the repository root. Commit the
catalogue, generated HTML and sitemap. Use `--check` to validate without
writing. Stale generator-managed pages are pruned from
`arcade/generated-manifest.json` and never include manually maintained
files such as `privacy.html` or `legal/terms.html`. Keep `/chainfall/privacy`,
`app-ads.txt`, `robots.txt`, `CNAME` and existing compliance sitemap entries
unchanged.

Set `testerFormUrl` in `arcade/site-config.json` to the official HTTPS
Google Form. Leave it empty to fall back to the studio support email.
Set `testerGroupEmail` to the private Android tester Google Group.
Optional per-game `play_optin_url` values can point at Play Console
opt-in links when those are delivered. Tester addresses are never
published on the site.

Run `python3 -m unittest tests.test_site_regression` to check deterministic
builds, empty catalogues, unsafe routes, privacy preservation and status
transitions.

Export web media from verified Launchpad captures with
`python3 scripts/export-web-media.py` when source files are available.
