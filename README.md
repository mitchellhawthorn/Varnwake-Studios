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

Edit `arcade/catalogue.json` and run `python3 scripts/build-arcade.py`
from the repository root. Commit the catalogue and generated HTML and sitemap.
The catalogue produces the arcade library, game pages and homepage showcase.
The first featured entry supplies the homepage and library hero.
Each entry requires a unique ID and slug. A removed or renamed entry also needs
its old generated route removed or redirected. GitHub Pages serves the committed
files directly, and visitors can browse with JavaScript disabled.

Only mark a platform available after checking the approved live release. Supply
the verified Google Play or App Store HTTPS URL, or a separately approved,
tested browser URL. The renderer omits platform buttons when unavailable.

### Multiply Mayhem media brief for Maya

Send Studio HQ approved assets from an identified build, with the version,
capture date, platform, feature shown and any restrictions on public use.

| Asset | Delivery specification |
| --- | --- |
| Hero artwork | 2400 × 1600 px or larger, 3:2 PNG or high-quality JPEG. Keep the subject inside the centre 70% for narrow crops. Identify concept art explicitly. |
| Card and social crops | 1600 × 900 px card master and 1200 × 630 px social crop. Keep subjects clear of the lower-right concept label. |
| Optional game logo | Transparent PNG, at least 1200 px wide. Supply a light-on-dark version. |
| Gameplay screenshots | 3–6 native-resolution captures, at least 1080 px on the short edge where supported. Preserve the real orientation and UI. Include brief descriptions. |
| Gameplay trailer | 15–30 seconds, H.264 MP4 with AAC if audio is present, 1080p in native orientation, 30 or 60 fps. Supply a poster frame and English WebVTT captions for speech or meaningful audio. |

Web delivery uses responsive WebP artwork, lazy-loaded captures and a native
video player with preload disabled. Keep the current concept labels until HQ
approves replacements. The first-game showcase uses concept artwork and
development targets while verified gameplay assets are pending.
