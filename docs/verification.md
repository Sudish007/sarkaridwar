# Verification: v1 build, iteration 1

Run on 10 to 11 December 2026 (IST) on the build machine (Windows, Node 24.16, Python 3.13 in `.venv-py`, Chrome stable). Nothing was pushed or deployed. Raw outputs are in `docs/evidence/`.

## 1. What was built

| Area | Where | Notes |
|---|---|---|
| Home | `src/pages/index.astro` | "Closing soon" strip, latest feed (20), type chips, qualification/org chips (shown only once a collection has 3 or more records) |
| Category hubs | `src/pages/[type]/index.astro` | `/jobs/`, `/admit-cards/`, `/results/`, `/answer-keys/`, `/syllabus/`, `/admissions/`. Empty hubs say so plainly and are `noindex` |
| Collections | `src/pages/org/[org].astro`, `src/pages/qualification/[tag].astro` | Built only with 3 or more records (design rule); `/org/upsc/` exists now |
| Detail template | `src/pages/exams/[slug].astro` | H1, status chip, "Last verified" date, official PDF / apply / official page buttons, answer block, timeline, key facts table, posts and vacancies, who can apply, conditions quoted from the notice, official links, FAQ, corrections, evidence quotes with PDF page links, disclaimer |
| Search and filter | `src/pages/search.astro` (Pagefind static index), `src/components/ExamList.astro` (client filter on lists, hidden without JS) | |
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
