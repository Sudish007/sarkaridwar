# Operations

How to watch the automatic publisher, change its limits, roll back a bad run and add a source. Setup and secrets are in `docs/deploy.md`. Which sources work is in `docs/sources.md`.

## What runs

`auto-publish.yml` runs every 3 hours at minute 23 UTC. In order: pipeline run, `gate-check`, pytest, `npm run build`, `npm run test:jsonld`, then one commit of `data/` to `main` and a `deploy.yml` run. If any earlier step fails, nothing is committed and `main` stays as it was.

## Monitor

| What | Where |
|---|---|
| Run history | Actions tab, workflow `auto-publish`, or `gh run list --workflow auto-publish.yml` |
| Counts for one run (published, updated, quarantined, skipped, failed sources) | The run's step summary (written by `python -m pipeline report`) |
| Items that failed a gate and why | `data/quarantine/report.md` (and `report.json`) in the repository |
| A failing pipeline | One open issue titled `auto-publish failing`, label `pipeline`. A repeat failure adds a comment to it |
| What each source returns right now | Run `probe.yml`, then read `docs/sources.md` from the artifact |
| Data commits | `git log --author sarkaridwar-bot -- data`. Messages read `data: auto-publish N new, M updated, Q quarantined (run ID)` |

Run it by hand: `gh workflow run auto-publish.yml`. Look at the last run: `gh run view --log` on the id from `gh run list`.

## Limits and thresholds

All values live in `config/publish.yaml`, not in code.

| Setting | Value | Meaning |
|---|---|---|
| `threshold` | 0.60 | Minimum confidence score to publish. Below it the item is quarantined |
| `caps.per_run` | 40 | New pages per run (env `PUBLISH_CAPS_PER_RUN` raises it for a backfill) |
| `caps.per_hour` | 60 | New pages per UTC hour |
| `caps.per_day` | 200 | New pages per UTC day |
| `run_time_budget_s` | 1500 | After this many seconds the run stops taking candidates and flushes what it has (job timeout is 40 minutes) |
| `per_source_max_new` | 12 | Candidates tried per source per run. Sources are served round-robin, never-seen notices before retries of quarantined ones |
| source `max_items` | 40 (default) | Rows read from one source list, set per source in `data/sources.yaml` |
| `quarantine.max_attempts` | 3 | Retries of an item that failed for a possibly temporary reason, then it is marked `abandoned` |
| `date_window_years` | back 1, forward 3 | Core dates outside this window fail the date check |
| `originality_run_words` | 8 | A summary that copies this many consecutive words from the source is replaced by the template sentence |

Backfill: `gh workflow run auto-publish.yml -f backfill=true -f max_candidates=120` (per-run cap 120, up to 120 candidates per source; the daily cap of 200 still applies). Counts per category and source: `python -m pipeline stats` writes `docs/counts.md`.

Items over a cap are not marked as seen, so a later run publishes them. Updates to an existing page do not count against the caps.

## Stop it

Set the repository variable `AUTO_PUBLISH` to `false` (Settings > Secrets and variables > Actions > Variables). The job is skipped on the next trigger. Delete the variable to resume. A run that is already going finishes first.

## Roll back a bad run

Every run that changes data makes exactly one commit by `sarkaridwar-bot`. Revert it and let the deploy rebuild:

```
git revert <commit-sha>
git push origin main
```

The revert runs `deploy.yml`. If a revert would delete every record, `deploy.yml` refuses to deploy an empty site. To stop the same notice coming back, set `AUTO_PUBLISH=false` first, or disable the source (below), because the next run will find the notice again when its page URL is no longer in `data/state/index.json`.

## Add or disable a source

1. Add an entry to `data/sources.yaml` with `enabled: false`: `id`, `adapter` (`notice-table`, `rss`, `listing`), `list_url`, `org`, `level`, and for `notice-table` a `link_pattern` that matches only notice links.
2. Read the site's terms or website policy page. Record the verdict in the entry as `tos: {verdict: allowed|unclear|forbidden, note: "..."}`.
3. Make sure the hosts the notices link to are in `data/allowlist.yaml` (`.gov.in`, `.nic.in` and `.ac.in` already are). Add any other official host to `exact_hosts` with a comment.
4. Run `probe.yml` from Actions (`gh workflow run probe.yml`, or push a change to the file while the branch is unmerged). The runner, not your laptop, decides: a host can time out from GitHub's network while it opens at home.
5. Enable the source (`enabled: true`) only when robots.txt allows `SarkariDwarBot`, the terms do not forbid automated reading, the probe parses at least 3 items and every item host is allow-listed. Remove the `reason:` line.
6. To switch a source off, set `enabled: false` and write the reason in `reason:`.

Never disable TLS verification, change the user agent or add a proxy to get past a block. A blocked site stays blocked and is listed in `docs/sources.md` with the reason; UPSC items are entered by hand with `python -m pipeline intake`.

## Accepted risk: no live end-to-end run yet
`auto-publish.yml` has not yet completed a scheduled run that publishes items from 3 or more sources. The probe on the Actions runner (`docs/sources.md`) and the local test suite, gate-check, build and JSON-LD checks cover each stage, but the full commit-and-deploy path has only been exercised by the pieces. After merging, run `gh workflow run auto-publish.yml` once, read the step summary and `data/quarantine/report.md`, and keep `AUTO_PUBLISH` ready to set to `false` until the first run looks right.

## Filters and channel link
/find/ reads /jobs-index.json (jobs and admissions). To show a WhatsApp or Telegram button set channels.whatsapp or channels.telegram in config/site.json (https URL only). Counts per kind, department, state and source: docs/counts.md (python -m pipeline stats).
