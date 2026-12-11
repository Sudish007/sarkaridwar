# SarkariDwar

Static-first portal for Indian central government job notifications. Astro 5 site, Python pipeline, no database, no server code.
Design: `docs/design.md`. Operations: `docs/operations.md`. Sources: `docs/sources.md`. Research: `docs/research.md`. Test results: `docs/verification.md`.

Deployed to GitHub Pages by `.github/workflows/deploy.yml`. URL, base path and noindex are set in `config/site.json`; see `docs/deploy.md`. `auto-publish.yml` runs every 3 hours and publishes items that pass the automatic gates, with no review step; see `docs/operations.md`. `verify.yml` is manual only.

## Run it

```
npm install
npm run build          # astro build + pagefind index into dist/
npm run preview        # http://127.0.0.1:4321
npm run test:jsonld    # JSON-LD structure + markup-vs-visible-text check (needs a build)
npm run lighthouse     # mobile Lighthouse against the preview server
```

Pipeline (Python 3.12+):

```
pip install -r pipeline/requirements.txt
python -m pipeline run                       # fetch bot-friendly sources -> extract -> validate -> gates -> data/exams or data/quarantine
python -m pipeline intake data/intake/<id>.json --who "name"   # hand-entered item (UPSC), same validation and queue
python -m pipeline amend <id> patch.json --who "name"   # reviewer edits, re-validated against the source text
python -m pipeline publish <id> --reviewer "name" --status approved
python -m pipeline check      # validates every published record
python -m pipeline gate-check # checks the data diff against the gates before a commit
python -m pipeline status     # LLM calls used today vs allowed
python -m pytest tests -q
```

Bots identify as `SarkariDwarBot` and respect robots.txt. UPSC blocks bots, so it is manual entry only (see `docs/verification.md`, Manual entry). `GEMINI_API_KEY` is optional. Without it, or when the free quota is used up, the rule-based fallback extractor runs and the site stays correct, only thinner.

## Layout

- `src/` Astro pages, layouts, components (`AdSlot` renders nothing until `config/site.json` ads are enabled), `data/quarantine/` items that failed a gate
- `data/exams/` published records (build input), `data/pending/` review queue, `data/sources.yaml` source registry
- `pipeline/` monitor, fetch, parse, extract, validate, budget, publish
- `config/models.yaml` model names and free-tier limits (edit here when Google changes them)
- `scripts/` JSON-LD validator and Lighthouse runner

The Astro project sits at the repository root instead of `/site` (design.md section 9) to keep the toolchain simple.

## Filters, channel button and counts
- /find/ filters jobs in the browser using /jobs-index.json (built by npm run build). Filters live in the URL (?state=bihar&qual=10th&dept=police&window=week&sort=date). Static landing pages /jobs/<facet>/ are built when 3 or more jobs match.
- To show a WhatsApp or Telegram button set channels.whatsapp or channels.telegram in config/site.json to an https URL. Empty means hidden.
- To add a source see docs/operations.md; item counts are in docs/counts.md.
- Checks: npm run test:filters, npm run test:contrast, npm run test:jsonld, node scripts/screenshots.mjs (writes docs/screens), npm run lighthouse.
