# Deploy

Hosting is GitHub Pages, built by `.github/workflows/deploy.yml` on every push to `main` (static Astro build, no server code).

## Where the URL comes from

One file decides it: `config/site.json`.

```json
"target": "github-pages",
"targets": {
  "github-pages":  { "origin": "https://sudish007.github.io", "base": "/sarkaridwar", "noindex": true },
  "custom-domain": { "origin": "https://sarkaridwar.com",     "base": "",             "noindex": false }
}
```

`origin` and `base` feed Astro (`site`, `base`), canonical URLs, Open Graph URLs, every JSON-LD `@id`/`url`/breadcrumb, all sitemaps, `robots.txt`, `llms.txt`, RSS and the internal links. `noindex: true` adds `<meta name="robots" content="noindex, follow">` to every page, so the temporary github.io copy does not compete with the real domain. It is a per-target flag, so the custom-domain build is unaffected. Note: `robots.txt` on a project site lives at `/sarkaridwar/robots.txt`, which crawlers do not read, so the meta tag is the control that works.

## Switch to sarkaridwar.com (after you buy it)

1. Change one line in `config/site.json`: `"target": "custom-domain"`.
2. Add a file `public/CNAME` containing exactly one line: `sarkaridwar.com`
3. Commit and push to `main`. The workflow rebuilds with canonical `https://sarkaridwar.com/...`, no noindex, sitemap and JSON-LD on the new host.
4. In the repo: Settings > Pages > Custom domain = `sarkaridwar.com`, then tick Enforce HTTPS once the certificate is issued (can take up to an hour after DNS resolves).
5. Add the DNS records below at the registrar.

### DNS records for GitHub Pages (apex `sarkaridwar.com`)

| Type | Host | Value |
|---|---|---|
| A | @ | 185.199.108.153 |
| A | @ | 185.199.109.153 |
| A | @ | 185.199.110.153 |
| A | @ | 185.199.111.153 |
| AAAA | @ | 2606:50c0:8000::153 |
| AAAA | @ | 2606:50c0:8001::153 |
| AAAA | @ | 2606:50c0:8002::153 |
| AAAA | @ | 2606:50c0:8003::153 |
| CNAME | www | sudish007.github.io |

Re-check these against GitHub's page "Managing a custom domain for your GitHub Pages site" before entering them. Optionally verify the domain in your GitHub account settings (Pages > Add a domain) to stop others claiming it.

With the apex as the custom domain, GitHub redirects `www.sarkaridwar.com` to the apex automatically once the `www` CNAME is in place.

## sarkaridwar.in to sarkaridwar.com

GitHub Pages serves one custom domain per site and cannot redirect a second domain by itself. Options:

1. Registrar or DNS-provider URL forwarding (301, path preserved if offered). Simplest, usually free.
2. Cloudflare (free plan): put `.in` on Cloudflare, add a Redirect Rule or Bulk Redirect from `sarkaridwar.in/*` to `https://sarkaridwar.com/${1}` with status 301. Needs the `.in` DNS records proxied.
3. A separate tiny Pages repo for `.in` containing only a page with `<meta http-equiv="refresh">` and a canonical to `.com`. Weakest for SEO, use only if 1 and 2 are unavailable.

Use 301 (permanent), not 302.

## Scheduled pipeline

`monitor.yml` and `verify.yml` have their `schedule:` blocks commented out, so they run only from Actions > Run workflow. To enable, uncomment the cron lines (minute 17 hourly for monitor, 20:40 UTC daily for verify; both are off-peak, not on :00).

- `monitor` writes only to `data/pending`, `data/state`, `data/budget` and opens a review PR. A guard step fails the run if it touches `data/exams`. Nothing reaches the site until a reviewer runs `python -m pipeline publish <id> --reviewer "name" --status approved` and merges.
- `GEMINI_API_KEY` is not set. Without it the rule-based extractor runs and the log says so; records are thinner but nothing is invented. Add the key under Settings > Secrets and variables > Actions > New repository secret. It is never stored in the repo.
- For the PR step, enable Settings > Actions > General > "Allow GitHub Actions to create and approve pull requests".
- `verify.yml` re-fetches official sources and triggers a `deploy` run, which keeps "Closes in N days" chips current.

## Local check of each mode

```
npm run build && npm run test:jsonld
```

For a local preview of the github-pages mode, open `http://127.0.0.1:4321/sarkaridwar/` after `npm run preview`.
