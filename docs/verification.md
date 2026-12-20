# Verification: v1 build, iteration 1

> Note: sections 1 to 3 describe the first build. The premium UI redesign (branch ui-premium-2026) replaced Box, Tile, Badge and ExamList with FeedList, FeedRow, Strip, TabStrip and Rail, and the site now builds 170 pages (169 plus /archive/). The latest figures are in the redesign sections and docs/evidence/.

Run on 10 to 11 December 2026 (IST) on the build machine (Windows, Node 24.16, Python 3.13 in `.venv-py`, Chrome stable). Nothing was pushed or deployed. Raw outputs are in `docs/evidence/`.

## 1. What was built

| Area | Where | Notes |
|---|---|---|
| Home | `src/pages/index.astro` | Hero, strips (3 or more items), day-grouped feed (`FeedList`, `FeedRow`) with tabs (`TabStrip`) and a side `Rail`. Empty parts are omitted |
| Category hubs | `src/pages/[type]/index.astro` | `/jobs/`, `/admit-cards/`, `/results/`, `/answer-keys/`, `/syllabus/`, `/admissions/`. Empty hubs say so plainly and are `noindex` |
| Collections | `src/pages/org/[org].astro`, `src/pages/qualification/[tag].astro` | Built only with 3 or more records (design rule); `/org/upsc/` exists now |
| Detail template | `src/pages/exams/[slug].astro` | H1, status chip, "Last verified" date, official PDF / apply / official page buttons, answer block, timeline, key facts table, posts and vacancies, who can apply, conditions quoted from the notice, official links, FAQ, corrections, evidence quotes with PDF page links, disclaimer |
| Search and filter | `src/pages/search.astro` (Pagefind static index), `src/pages/find/index.astro` (client filters on `jobs-index.json`) and the "Load more" control in `src/components/FeedList.astro` (hidden rows stay in the HTML, noscript link to `/jobs/`) | |
| Machine files | `sitemap.xml` (index), `sitemap-pages.xml`, `sitemap-exams.xml`, `news-sitemap.xml` (last 2 days only), `robots.txt`, `llms.txt`, `feed/{type}.xml` | All generated from the same JSON |
| JSON-LD | `src/lib/jsonld.ts` | Organization, WebSite + SearchAction, BreadcrumbList, ItemList, Article, FAQPage, JobPosting (only while the apply window is open and an apply link exists) |
| Ads | `src/components/AdSlot.astro`, `AdLoader.astro` | `config/site.json` has `ads.enabled: false`, so slots render nothing and no ad script loads. Slot positions: after timeline, mid-content, hub-mid, home-mid |
| Static pages | `about`, `how-we-verify`, `corrections`, `contact`, `privacy`, `disclaimer` | Contact has no address yet (owner to add, see section 7) |
| Pipeline | `pipeline/` | `python -m pipeline run / amend / publish / check / status / verify` |
| Workflows | `.github/workflows/monitor.yml` (hourly), `verify.yml` (daily), `deploy.yml` (on push; Cloudflare publish job is `if: false`) | Written, not pushed |

Brand: SarkariDwar, sarkaridwar.com (design D1, resolved). No "Sarkari Result" name, logo or text is used anywhere.

## 2. Seeded content (real, from upsc.gov.in)

All three came through the pipeline (fetch, rule-based extraction, validation, pending queue), were amended with extra quoted fields (`data/seed-patches/*.json`), re-validated against the source text, and published with review status `seed-checked-against-source`. The pages say "editor review pending" until the owner approves them.

| Exam | Official notice | Facts shown (each quoted from the PDF) |
|---|---|---|
| NDA and NA Examination (I), 2027 | Notice No. 3/2027, PDF `Notif-NDANA-I-27-Engl-02122027.pdf` | Notified 2 Dec 2026, apply 2 to 22 Dec 2026, exam 11 Apr 2027, 394 vacancies (6 rows that sum to 394), fee Rs. 100, born 1 Jul 2008 to 1 Jul 2011 |
| CDS Examination (I), 2027 | Notice No. 4/2027-CDS-I, PDF `Notif-CDSE-I-27-Engl-02122027.pdf` | Notified 2 Dec 2026, apply 2 to 22 Dec 2026, exam 11 Apr 2027, 451 vacancies (100 + 26 + 32 + 275 + 18), fee Rs. 200, age rules per course |
| CISF AC (Exe) LDCE 2027 | PDF `Notif-CISF-AC-EXE-LDCE-2027-Engl-251126.pdf` | Notified 25 Nov 2026, apply 25 Nov to 15 Dec 2026, hard copy by 1 Jan 2027, exam 14 Mar 2027, 7 vacancies, max age 35 on 1 Aug 2027, no fee stated (shown as "Not stated in the notification") |

`python -m pipeline check` re-validates every published record against the cached source text: **check: ok**.

## 3. Pipeline end to end on real notices

Command (iteration 1, no `GEMINI_API_KEY` on this machine):

```
python -m pipeline run --only upsc-active --match "<6 UPSC exam pages>"
```

Run A (NDA, CDS, CISF) and run B (ESE Prelims 2027, Geo-Scientist Prelims 2027, IFoS Main 2026). Both runs: `rc 0`, `queued: 3`, `failed: []`. Real network fetches from `www.upsc.gov.in`, PDFs parsed with pdfplumber (42, 42 and 22 pages for run A).

Current review queue (`data/pending/`, each with a `.md` review sheet showing the quote and page for every field):

| Candidate | Result |
|---|---|
| `upsc-engineering-services-preliminary-exam-2027` | 5 fields with quotes (notification 16 Sep 2026, apply 16 Sep to 6 Oct 2026, fee Rs. 200, exam 31 Jan 2027). Status closed. 0 validation problems |
| `upsc-combined-geo-scientist-preliminary-exam-2027` | 5 fields with quotes. Status closed. 0 validation problems. Vacancy total left empty (see fix below) |
| `upsc-indian-forest-service-main-exam-2026` | Marked PARTIAL. The page links only question-paper PDFs; the sheet flags "file name does not look like a notification" and "needs_ocr" (scanned PDF) |

Bugs found and fixed during the run:
- upsc.gov.in returns 403 to any bot-named User-Agent. Resolved by decision D11: the per-source `user_agent` override was removed and UPSC is now manual entry (see section 7).
- UPSC serves an HTML 404 page at `/robots.txt` with status 200. The fetcher now only parses `text/plain` robots files.
- The vacancy rule first matched "Total 600 Marks" in the Geo-Scientist scheme table. The rule now rejects totals followed by "Marks"; the field is left empty rather than wrong.
- `selectolax.parser` (Modest backend) is removed in selectolax 1.x; switched to the lexbor backend.

Degradation (no key, quota, errors), covered by `tests/test_pipeline.py` with mocked HTTP:
- No key: fallback extractor runs, job exits 0 (this whole iteration ran that way).
- HTTP 429: model marked blocked for the UTC day, `BudgetExhausted`, fallback used, exit 0.
- Budget counter stops at 90 percent of the configured daily limit (`config/models.yaml`).
- HTTP 401/403 from Gemini: `FatalAuth`, job exits 2 so GitHub emails the owner.
- Invalid model JSON: one retry, then fallback.
- A quote not found verbatim in the source, or a value not present in its own quote, is flagged and the field is removed.

`python -m pytest tests -q`: **15 passed**.

Not tested live: the Gemini call itself (no API key here). The request shape follows the `generateContent` REST API; first live call should be the manual `workflow_dispatch` smoke test.

## 4. Site build and local preview

- `npm run build`: rc 0, 19 HTML pages, Pagefind indexed 17 pages.
- `npm run preview` on `http://127.0.0.1:4321`: home, hubs, exam pages, `robots.txt`, `llms.txt`, `sitemap.xml`, `news-sitemap.xml`, `feed/jobs.xml` all return 200.

## 5. Lighthouse, mobile (`node scripts/run-lighthouse.mjs`, Lighthouse 12, default mobile throttling)

Budget from design.md: performance 90, accessibility 95, SEO 95 (plus best practices 90). Result: **LIGHTHOUSE BUDGET OK**. Raw: `docs/evidence/lighthouse-mobile.json`.

| Page | Perf | A11y | SEO | Best pr. | LCP | CLS | TBT |
|---|---|---|---|---|---|---|---|
| `/` | 97 | 100 | 100 | 100 | 756 ms | 0 | 184 ms |
| `/jobs/` | 100 | 100 | 100 | 100 | 755 ms | 0 | 0 ms |
| `/admit-cards/` (empty, noindex by design) | 100 | 100 | 66 | 100 | 756 ms | 0 | 0 ms |
| `/exams/upsc-nda-na-exam-i-2027/` | 100 | 100 | 100 | 100 | 757 ms | 0 | 27 ms |
| `/exams/upsc-cds-exam-i-2027/` | 100 | 100 | 100 | 100 | 755 ms | 0 | 24 ms |
| `/exams/upsc-cisf-ac-exe-ldce-2027/` | 99 | 100 | 100 | 100 | 755 ms | 0 | 95 ms |
| `/search/` | 100 | 100 | 100 | 100 | 1058 ms | 0.01 | 0 ms |
| `/about/` | 100 | 100 | 100 | 100 | 755 ms | 0 | 0 ms |

The SEO score of 66 on `/admit-cards/` comes only from the `is-crawlable` audit. Empty hubs carry `noindex` on purpose (thin-content rule), so the runner reports that score but does not apply the SEO budget to noindex pages. Home TBT varies between runs (125 to 218 ms) on this machine; it is the inline theme and ad-loader scripts plus local CPU noise.

Lab numbers on localhost are not field Core Web Vitals; real CWV needs CrUX or Search Console data after launch.

Readable text: body text is 17 to 18 px (`clamp(1.0625rem, ..., 1.125rem)`), table and meta text 16 px, tap targets at least 44 px.

## 6. JSON-LD validation (`npm run test:jsonld`)

`scripts/validate-jsonld.mjs` parses every JSON-LD block in `dist/`, checks Google's required properties per type, and checks that marked-up values are visible on the page (JobPosting title equals the H1, `validThrough` and `datePosted` appear as visible dates, FAQ questions and answers appear verbatim, Article `dateModified` matches the visible "Last verified" date, closed exams carry no JobPosting).

Result: 19 pages, 23 blocks (BreadcrumbList 10, JobPosting 3, Article 3, FAQPage 3, ItemList 2, Organization 1, WebSite 1), **0 errors**. Raw: `docs/evidence/jsonld-report.json`.

Negative test (`node scripts/test-jsonld-negative.mjs`) mutates copies of a built exam page and confirms the validator fails: CAUGHT validThrough not visible, CAUGHT JobPosting missing hiringOrganization, CAUGHT FAQ answer differs from visible text, CAUGHT invalid JSON.

Limit: this is a local check of the same required fields. Google's Rich Results Test needs a public URL, so it was not run.

## 7. Known gaps and owner decisions

- **D11 (resolved): UPSC and User-Agent.** The browser-style User-Agent used for upsc.gov.in is removed, along with the per-source `user_agent` option. Every automated fetch sends `SarkariDwarBot/1.0 (+https://sarkaridwar.com/how-we-verify/)` and honours `robots.txt` (an unreachable robots.txt counts as disallowed). Only sources that allow bots are enabled; none is enabled right now. UPSC is `adapter: manual` in `data/sources.yaml`: `run` skips it, and `Fetcher` refuses any request to upsc.gov.in (`ManualOnly`), so `verify` lists the UPSC records under `manual_only` and re-checks them by hand. The 3 published UPSC records and the 3 queued ones are unchanged.
- **Manual entry (UPSC and any other bot-blocking source).**
  1. Open the official notice in a browser. Save its text (the page text and the PDF text, with a `[[PDF PAGE n]]` line before each PDF page) to `data/intake/<id>.txt`.
  2. Copy `data/intake/TEMPLATE.json` to `data/intake/<id>.json` and fill it in. `official_url` (the official notification page or PDF, on the allow-list) and `last_verified` (the date you read it, YYYY-MM-DD) are required. `record.links` must contain `official_url`. Every date, number and fee needs an `evidence` entry with a quote copied verbatim from the text file.
  3. Run `python -m pipeline intake data/intake/<id>.json --who "your name"`. The file goes through the same schema, allow-list and quote-in-source checks as an automated candidate. If anything fails it prints the problems and queues nothing. If it passes, the record is written to `data/pending/<id>.json` with a review sheet and `extractor: manual-entry`.
  4. A second look at the review sheet, then `python -m pipeline publish <id> --reviewer "name"` as usual.
  Covered by tests in `tests/test_pipeline.py` (intake accepted, missing date, invented quote, off-list URL, upsc.gov.in never requested, honest User-Agent).
- Only one source adapter works (UPSC active examinations). SSC, IBPS, NTA and RRB are registered but disabled with the reason written next to each.
- Hindi `/hi/` routes and `hreflang` pairs (design section 6) are not built in this iteration; pages are English only, so no `hreflang` is emitted.
- OG images are not generated; pages use `twitter:card=summary` with no image.
- Contact page has no address yet. A monitored address is needed before launch.
- The three published records are seed-checked by the build agent, not reviewed by the owner.
- Status chips are computed at build time (`BUILD_DATE` env can pin it); `verify.yml` triggers a daily rebuild so "Closes in N days" stays current.
- Astro sits at the repo root, not `/site` (design section 9).
- Disk ran out once during Lighthouse (temp profiles); one script was truncated and rewritten. All other files were checked for zero length.

## 8. Live verification: auto-publish and light theme (2026-12-11)
Site: https://sudish007.github.io/sarkaridwar/ (GitHub Pages, temporary host, `noindex` by design in `config/site.json`).

### Auto-publish on the Actions runner (no human step)
| Run | Result |
|---|---|
| [48727447494](https://github.com/Sudish007/sarkaridwar/actions/runs/48727447494) | failed at push: `git pull --rebase` refused dirty tracked files. Fixed in fix/live-1 (`--autostash`). |
| [48728179671](https://github.com/Sudish007/sarkaridwar/actions/runs/48728179671) | 8 new (all ISRO), 39 quarantined. JPSC/HSSC/UKSSSC PDFs were parsed as HTML (title = URL). Fixed in fix/live-2 (PDF candidates, link-text titles, title-is-a-URL gate, readable-text check). |
| [48731086469](https://github.com/Sudish007/sarkaridwar/actions/runs/48731086469) | 4 new (HSSC), 31 deferred by the hourly cap (12/hour). |
| [48732778479](https://github.com/Sudish007/sarkaridwar/actions/runs/48732778479) | 8 new (HSSC 5, ISRO 3). |
| [48734172644](https://github.com/Sudish007/sarkaridwar/actions/runs/48734172644) | 3 new (ISRO). APSC (added in fix/live-3) times out from the runner; disabled again. |
| [48741019567](https://github.com/Sudish007/sarkaridwar/actions/runs/48741019567) | 4 new (ICMR, added in fix/live-4 after runner probe [48735223517](https://github.com/Sudish007/sarkaridwar/actions/runs/48735223517)). Deploy [48741559239](https://github.com/Sudish007/sarkaridwar/actions/runs/48741559239) failed its Lighthouse gate once (TBT 1047 ms on `/`), passed on re-run (perf 96). |

Published by the bot: **27 entries from 3 sources**: ISRO 14, HSSC 9, ICMR 4 (21 job, 6 result). The threshold stayed 0.60. 34 items are quarantined and listed in `data/quarantine/report.md`. JPSC and UKSSSC PDFs use legacy-font (Kruti Dev) text, which holds no checkable facts, so they stay quarantined. 30 exam ids, all unique, and 30 unique official pages.

Every data push triggered `deploy.yml` (workflow_dispatch from the publish job), and each of those deploys succeeded.

### Idempotence
Runs [48754060227](https://github.com/Sudish007/sarkaridwar/actions/runs/48754060227) and [48755862012](https://github.com/Sudish007/sarkaridwar/actions/runs/48755862012) published 0 but still rewrote quarantine files. ICMR pages carry per-request CSP nonces, and Hindi-only or Latin-identical titles collided on one id. These were fixed in fix/live-5 (HTML change hash over visible text, URL-hash id fallback) and fix/live-6 (an id owned by another URL gets a URL-hash suffix).
Final pair: [48756824054](https://github.com/Sudish007/sarkaridwar/actions/runs/48756824054) re-did 1 item under its new id. [48757289519](https://github.com/Sudish007/sarkaridwar/actions/runs/48757289519) reported 0 published, 0 updated, 0 quarantined, 34 quarantine_unchanged and 28 skipped_known, then printed "no data change, nothing to commit". It made no commit and started no deploy.

### Schedule and kill switch
`gh workflow list`: auto-publish is active (id 449419205). `.github/workflows/auto-publish.yml` on main has `cron: "23 */3 * * *"`.
`gh variable set AUTO_PUBLISH --body false` followed by a dispatch gave run [48731415162](https://github.com/Sudish007/sarkaridwar/actions/runs/48731415162): conclusion `skipped`, job `publish` skipped. The variable was then deleted (`gh variable list`: none).

### Theme (Playwright, live URL, `colorScheme: 'dark'`)
`SHOT_BASE=https://sudish007.github.io/sarkaridwar node scripts/screenshots.mjs`: all checks PASS. Under a dark OS preference the page renders light: `data-theme` is null and the body background is rgb(251, 250, 247). The toggle persists dark across reloads with no flash, and toggling back restores light. The page has no text under 14px and no horizontal scroll at 375px.
Category colours resolve to the light palette under dark emulation on `/`, `/jobs/` and `/results/`: jobs #1d5fd1, results #1a7f3c, admit #7a3fc4, answer key #c25a00, syllabus #00798c, admission #c2276b.

### JSON-LD
`npm run test:jsonld` on `dist` (built from main d868226): 49 pages, 108 blocks (BreadcrumbList 40, Article 30, FAQPage 30, JobPosting 3, ItemList 3, Organization 1, WebSite 1), **0 errors**.
Live spot check: `/`, `/jobs/`, `/results/` and three bot-published detail pages (ICMR, HSSC, ISRO) return 200. All their JSON-LD blocks parse (Article, BreadcrumbList, FAQPage on detail pages).

### Lighthouse 12.8.2, mobile (default throttling), against the live URL from this laptop
Raw reports: `docs/evidence/lighthouse-live-{home,jobs,results,detail}.json` and `-run2.json`. Detail page: `/exams/icmr-advertisement-no-icmr-rectt-sc-d-02-2026-rpcell-scientis-72caf404/`.

| Page | Perf (run 1 / run 2) | A11y | Best practices | SEO | LCP | CLS | TBT (run 1 / run 2) |
|---|---|---|---|---|---|---|---|
| `/` | 93 / 100 | 100 | 100 | 63 | 1131 ms | 0 | 320 / 50 ms |
| `/jobs/` | 83 / 90 | 100 | 100 | 63 | 1086 ms | 0 | 700 / 421 ms |
| `/results/` | 89 / 91 | 100 | 100 | 63 | 1294 ms | 0 | 448 / 336 ms |
| detail (ICMR) | 86 / 100 | 100 | 100 | 63 | 1050 ms | 0 | 552 / 4 ms |

SEO 63 comes from one failing audit, `is-crawlable`: the github.io host serves `<meta name="robots" content="noindex, follow">` on purpose. It goes away with the custom-domain target. The performance spread is total blocking time on this laptop's CPU under 4x throttling. On the Actions runner the same pages score 96 to 100 (deploy 48741559239). LCP is about 1.1 s and CLS is 0 on every page.
## Rework v2 Part B verification (local, 2026-12-11)
- pytest: 103 passed. pipeline gate-check: 118 records ok. npm run build ok. test:jsonld: 0 errors (180 pages). test:contrast: OK (76 text pairs, 34 graphic pairs, light and dark).
- test:filters (Playwright): 11 checks pass (state, qualification, date window, sort by last date, URL restore, clear, no-match).
- Screenshots: docs/screens, home / listing (/jobs/) / filter (/find/?state=...) / detail at 375, 768, 1280; no horizontal scroll at 375, no text under 14px.
- Lighthouse mobile (local preview, docs/evidence/lighthouse-mobile.json): /, /jobs/, /find/, /jobs/bihar/, /documents/, one detail page: performance 100, accessibility 100, best practices 100, SEO 63 (noindex on github.io by design), CLS 0, LCP under 1 s.
- Home HTML 71 KB, 150 links. Home shows only boxes with data; Admissions, Syllabus, Scholarships, Yojana, Railway, Bank and Teaching are hidden until records exist (none published yet).

## Review round 1 fixes (ui-review.json)

| Finding | Fix | Evidence |
|---|---|---|
| Year read as vacancy count (ISRO) | `_vacancy_ok` rejects 1990-2100 in both extractors; bad value and its evidence removed from the record | `test_year_is_never_a_vacancy_count` |
| Misfiled 10th/12th boxes | Tags come from the title; the notice body is read only for recruitment notices; `B.E` no longer matches the word "be"; 39 records re-tagged | `test_qualification_only_when_the_text_states_it` |
| Answer Keys mix | Could not reproduce: all 5 records in the box are answer keys (3 UKSSSC "uttarkunji", NTA provisional key, SSC final key). Kind rules unchanged | data listing |
| Duplicates across boxes | Facet boxes skip any item already shown above; boxes under 4 items are hidden | homepage build: 5 boxes with >= 5 items |
| Weak titles | `shortTitle` drops "Important Notice:" lead-ins, "Home / Careers" and portal text, caps at 90 characters; used in tiles, boxes, strips, lists and the find index | home screenshot |
| Candidate list published as job | `is_candidate_list` quarantines such jobs in the gate; the ISRO shortlist record is refiled as a result with a visible correction (published records cannot be deleted, gate-check blocks it); 3 CSBC invalid-application lists refiled as results | `test_candidate_list_documents_are_not_jobs` |
| Notices filed under jobs | `isRecruit` keeps schedules, press releases, corrections and candidate notices out of Latest Jobs, tiles, /find/ and landing pages (69 job records, 38 recruitment). State landing pages now need 3 recruitment records and none qualifies yet; /jobs/psu/ and /jobs/engineering/ exist | build |
| Find rows without colour or badges | Rows take the department colour and New / closing badges | filter-1280 screenshot |
| Volume and concentration | Not changed here. Enabling a source needs a probe on the Actions runner (docs/sources.md). Published count stays 118 (117 after refiling is unchanged; none deleted) | docs/counts.md |

Results after the fixes: pytest 106 passed, gate-check ok (118 records), build ok, JSON-LD 0 errors, contrast OK, filter test 11 PASS, screenshots 12 files plus dark home, Lighthouse mobile (base /sarkaridwar, 6 pages): perf 97-100, accessibility 100, best practices 100, SEO 63 (github.io noindex), CLS 0.

## Open-point decisions
Search stays Pagefind for free text; `/find/` filters use `jobs-index.json`. Homepage boxes hold 15 items. WhatsApp/Telegram buttons come from `config/site.json` `channels` and stay hidden until set.

## Review round 2 (ui-review.json)
- Homepage boxes now include Police and Defence, PSU and Research, State-wise and Documents beside the kind boxes. Boxes with fewer than 3 items stay hidden: Admissions, Syllabus, Scholarships, Yojana, 10th/12th/Graduate/ITI, Railway, Bank and Teaching have no (or too few) records yet because tags are taken only from stated text and the enabled sources do not publish them. They appear automatically when data arrives. Nav links to empty kinds are hidden the same way.
- Nav wraps at 900px and above, so nothing is clipped at 1280px.
- /find/ 'Show more' was visible with 2 rows because a CSS display rule overrode the hidden attribute; a global [hidden] rule fixes it and filter-test asserts it.
- /jobs/ lists all 72 job-kind notices; /find/ filters the 23 that announce a recruitment or admission. The /jobs/ header now says so.
- Tiles and rows use shortTitle (strips 'Advertisement No. <code> -'). Tile hues: muddy olive and mustard replaced by teal-green and magenta (contrast checked).
- Detail page: per-post age notes fill the Age table, FAQ answers are visible, evidence uses readable labels inside a collapsed details element.
- Hindi rows: DevaFit font face with size-adjust 88 percent.
- Volume is unchanged: 118 records, 8 of 158 sources enabled. More sources need runner probes (Actions), not done in this step.
- Run: pytest 106 passed, gate-check ok (118), build ok (167 pages), JSON-LD 0 errors (167 pages, report regenerated), contrast OK, test:filters 12 PASS, screenshots OK (docs/screens, 375/768/1280), Lighthouse mobile perf 99-100, a11y 100, BP 100, CLS 0 (SEO 63 is noindex on github.io).

## UI premium redesign (Direction A)

Run on branch ui-premium-2026, local build, `BUILD_DATE` unset.

| Check | Command | Result |
|---|---|---|
| Unit tests | `python -m pytest tests -q` | 106 passed |
| Build | `npm run build` | exit 0, 169 HTML pages in dist (170 routes per the Astro count including the sitemap index) |
| Title tests | `npm run test:titles` | passed |
| JSON-LD | `npm run test:jsonld` | 0 errors |
| Contrast | `npm run test:contrast` | OK, light and dark (45 text pairs >= 4.5, 20 graphic pairs >= 3) |
| Filters | `npm run test:filters` | all PASS |
| Layout | `npm run screenshots` | all PASS (no horizontal scroll at 375, no text under 14px, body 17px, theme checks) |
| Lighthouse | `npm run lighthouse` against `npm run preview` (base `/sarkaridwar/`) | table below |

Lighthouse 12.8, mobile, default throttling, local preview:

| Page | Perf | A11y | Best practices | LCP | CLS |
|---|---|---|---|---|---|
| / | 100 | 100 | 100 | 1506 ms | 0 |
| /jobs/ | 100 | 100 | 100 | 1504 ms | 0 |
| /find/ | 100 | 100 | 100 | 1356 ms | 0 |
| /results/ | 100 | 100 | 100 | 1358 ms | 0 |
| /archive/ | 100 | 100 | 100 | 1205 ms | 0 |
| /documents/ | 100 | 100 | 100 | 1205 ms | 0 |
| /exams/icmr-advertisement-...-f1a4db4c/ | 100 | 100 | 100 | 1205 ms | 0 |

SEO scores read 63 on every page because `config/site.json` sets `noindex` before launch (is-crawlable fails by design). Live SEO scores are in section 8.

Decisions that changed behaviour:
- Archive route `/archive/` lists closed notices grouped by month; hubs exclude closed items.
- Display titles: lists and the detail h1 use a shortened `displayTitle`; the full `Official title` stays visible under the h1. Article JSON-LD headline and the breadcrumb name use `displayTitle` so markup matches the visible h1.
- Grouping: feed lists group by day (today, yesterday, this week, earlier); repeat updates of one notice collapse into one row.
- Detail page: breadcrumb, answer card, key-facts list, sticky Apply / Official notification column (bottom bar under 1024px, replacing the quick-links bar), up to five related notices from the same org or dept.

Known gaps: Lighthouse was run locally, not against the live URL; SEO is not scored while noindex is on.

## Live verification of the premium UI (GitHub Pages)
Deployed from main at `37ad61e` (deploy run 48983070364, success). URL: https://sudish007.github.io/sarkaridwar/. Checked with Playwright (Chrome headless) against the live site.

Pages: home `/`, listing `/jobs/`, find `/find/`, detail `/exams/<richest record>/` (Combined Defence Services Examination (I), 2027).
Viewports: 375, 768, 1280, 1440 wide.

| Check | Result |
|---|---|
| HTTP status of the 4 pages at each width | 200 in all 16 runs |
| New UI live (feed rows with `row-title`, `pill` status chips, strips) | yes on home |
| Visible empty boxes (section, aside, list, details, table, chip with no text) | 0 in all 16 runs |
| Chips or text reading "(0)" | 0 in all 16 runs |
| Closed posts in the home "Latest" strip (each linked page checked for a Closed chip) | 0 of 4 |
| Horizontal scroll overflow | none |
| Page errors in the console | 0 |

Result: 16 of 16 page and width runs passed.

## Live verification of the tile homepage (GitHub Pages)
Deployed from main at `b696e76` (deploy run 50586693252, success). URL: https://sudish007.github.io/sarkaridwar/. Checked with Playwright (Chrome headless, cache-busting query) against the live home page. Screenshots: `docs/screens/live-375.png`, `live-768.png`, `live-1280.png`, `live-1440.png`.
| Width | Tiles (above boxes) | Boxes per row (expected) | Empty boxes | "(0)" chips | Closed items in boxes | Equal row heights / max slack under last item | X overflow | Console errors | Result |
|---|---|---|---|---|---|---|---|---|---|
| 375 | 6, yes | 1,1,1,1,1 (1) | 0 | 0 | 0 | yes / 1px | 0 | 0 | pass |
| 768 | 6, yes | 2,2,1 (2) | 0 | 0 | 0 | yes / 1px | 0 | 0 | pass |
| 1280 | 6, yes | 3,2 (3) | 0 | 0 | 0 | yes / 1px | 0 | 0 | pass |
| 1440 | 6, yes | 3,2 (3) | 0 | 0 | 0 | yes / 1px | 0 | 0 | pass |
Dead whitespace: every box row fills the full width (desktop second row is two half-width boxes; tablet last box spans full width), and no box has more than 1px of empty space below its last item. Page height: 4398 / 3023 / 2212 / 2212 px.
Result: 4 of 4 widths passed.
