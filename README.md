# Varnwake-Studios
Official Varnwake Studios website

## Run locally

Serve the repository root with `python3 -m http.server 3000`.
The production 404 uses absolute GitHub Pages URLs so it works from arbitrary
missing paths. Test its recovery links on the deployed site.

## Publish on GitHub Pages

1. Open **Settings → Pages → Build and deployment**.
2. Set **Source** to **Deploy from a branch**, choose **main** and **/(root)**,
   then save.
3. When GitHub reports the site is published, enable **Enforce HTTPS** and
   verify the site and a nonexistent route at
   https://mitchellhawthorn.github.io/Varnwake-Studios/.

For a future custom domain, verify ownership in GitHub account settings, add the
domain under the repository’s Pages settings, and configure its DNS using
GitHub’s Pages instructions. Update all canonical URLs, social metadata,
sitemap, robots.txt and 404 links to the verified HTTPS origin.

## Commercial launch inputs

- Supply an authorised public support channel, approved game terms where
  applicable, and the official Google Play listing URLs. Use the live studio
  homepage as the developer website once verified.
- Review each game separately before publishing its privacy policy. Verify the
  responsible operator and contact, collection and sharing, purposes, third
  parties and advertising SDKs, purchase processing, retention and deletion,
  user rights, and applicable regional or age requirements. Align the final
  policies with each game's Play Console Data safety disclosures.
- Replace the comment in `app-ads.txt` with the actual authorised AdMob seller
  records. AdMob crawls the root of the developer website host. This repository
  is currently designed for a GitHub Pages project subpath, so its copy alone
  cannot establish verification. On a future custom domain served by this
  site, confirm HTTPS returns the authorised file at `/app-ads.txt`. A
  separately managed host-root file is another option if the studio controls
  it. Check the crawl status in AdMob.
- Replace the gameplay media placeholder only with studio-approved captures.
  Current game illustrations are illustrative concept placeholders.
