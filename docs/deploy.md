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
`auto-publish.yml` runs every 3 hours (minute 23 UTC) and publishes without a review step. `verify.yml` is still manual (its `schedule:` block is commented out). Operations, limits and rollback are in `docs/operations.md`.
- Repository settings needed: Settings > Actions > General > Workflow permissions = "Read and write permissions" (the job commits `data/` to `main` and starts `deploy.yml`). If `main` has branch protection, allow `sarkaridwar-bot` to push, or the commit step fails and nothing is published.
- Secrets and variables: `GEMINI_API_KEY` (optional secret) is not set. Without it the rule-based extractor runs and records are thinner but nothing is invented. Add it under Settings > Secrets and variables > Actions > New repository secret. It is never stored in the repo.
- Kill switch: set the repository variable `AUTO_PUBLISH` to `false` (Settings > Secrets and variables > Actions > Variables). The job is skipped on the next trigger. Delete the variable to resume.
- Failures: a failing run opens or updates one issue titled `auto-publish failing` (label `pipeline`). Items that fail a gate are listed in `data/quarantine/report.md`.
- `verify.yml` re-fetches official sources and triggers a `deploy` run, which keeps "Closes in N days" chips current. Enable it by uncommenting its cron line (20:40 UTC daily).
## Local check of each mode

```
npm run build && npm run test:jsonld
```

For a local preview of the github-pages mode, open `http://127.0.0.1:4321/sarkaridwar/` after `npm run preview`.
