# SarkariDwar

Static-first portal for Indian central government job notifications. Astro 5 site, Python pipeline, no database, no server code.
Design: `docs/design.md`. Research: `docs/research.md`. Test results: `docs/verification.md`.

Deployed to GitHub Pages by `.github/workflows/deploy.yml`. URL, base path and noindex are set in `config/site.json`; see `docs/deploy.md`. The monitor and verify schedules are disabled (manual dispatch only).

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
python -m pipeline run                       # fetch bot-friendly sources -> extract -> validate -> data/pending
python -m pipeline intake data/intake/<id>.json --who "name"   # hand-entered item (UPSC), same validation and queue
python -m pipeline amend <id> patch.json --who "name"   # reviewer edits, re-validated against the source text
python -m pipeline publish <id> --reviewer "name" --status approved
python -m pipeline check      # validates every published record
python -m pipeline status     # LLM calls used today vs allowed
python -m pytest tests -q
```

Bots identify as `SarkariDwarBot` and respect robots.txt. UPSC blocks bots, so it is manual entry only (see `docs/verification.md`, Manual entry). `GEMINI_API_KEY` is optional. Without it, or when the free quota is used up, the rule-based fallback extractor runs and the site stays correct, only thinner.

## Layout

- `src/` Astro pages, layouts, components (`AdSlot` renders nothing until `config/site.json` ads are enabled)
- `data/exams/` published records (build input), `data/pending/` review queue, `data/sources.yaml` source registry
- `pipeline/` monitor, fetch, parse, extract, validate, budget, publish
- `config/models.yaml` model names and free-tier limits (edit here when Google changes them)
- `scripts/` JSON-LD validator and Lighthouse runner

The Astro project sits at the repository root instead of `/site` (design.md section 9) to keep the toolchain simple.
