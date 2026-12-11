# Phase 1 Research: Government Jobs / Results / Admit Card Portal

Scope: understand how Sarkari-Result-style sites are arranged, fed, monetised and ranked, then define a cleaner, policy-safe, SEO and GEO-ready version. Reference sites studied: `https://sarkariresult.com.cm/` and `https://www.sarkariresult.com/2026/bpsc-aedo-16-2026/`.

Method: raw HTML of both reference sites and the main `sarkariresult.com` home page was fetched and inspected (script tags, `<ins class="adsbygoogle">` counts, JSON-LD, robots.txt, sitemap index, link patterns). Policy claims come from Google documentation found by web search. Items marked **[Inference]** are my reasoning, not observed fact. Items marked **[Unverified]** are claims I could not confirm.

---

## 1. How the reference pages are arranged

### 1.1 Observed facts

| Item | `sarkariresult.com.cm` (homepage) | `sarkariresult.com` (homepage / detail) |
|---|---|---|
| CMS / theme | WordPress, GeneratePress theme + GenerateBlocks (`gb-headline` classes) | Same stack (WordPress, GeneratePress) |
| SEO plugin | Yoast-style robots block and `sitemap_index.xml` | Sitemap at `/sitemap_index.xml` with `post-sitemapN.xml` files (many pages, new `lastmod` every few hours) |
| Homepage anchors | 208 `<a href>` | 362 `<a href>` |
| Homepage visible copy | Short intro, a "Top Sarkari Result Pages" keyword link block, long keyword paragraphs ("Sarkari Result Bihar", "Sarkari Result Hindi"), an FAQ | 21 `<h2>` headings, most of them keyword-style SEO text ("Sarkari Result 2026 : All Government Job Updates in One Place", "Sarkari Naukri for Government Jobs") |
| Schema.org on page | WebSite+SearchAction, BreadcrumbList, NewsArticle | Home: WebSite, Organization, Article, FAQPage. Detail: Organization, WebSite, WebPage, **BlogPosting**, BreadcrumbList. **No JobPosting or Event markup was found.** |

Both sites are table/list heavy. The category entry points on the `.cm` site are flat URLs such as `/admit-card/`, `/answer-key/`, `/admission/`. The post list on both sites is the core of the homepage: a grid of columns, each a titled box ("Result", "Admit Card", "Latest Jobs", "Answer Key", "Syllabus", "Admission", "Certificate Verification", "Important") holding a plain list of the newest links. This list structure is what the brief calls the "multi-column list layout"; the headings text itself is delivered through JavaScript-free HTML lists of anchors, which is why the home page carries 200 to 360 links.

### 1.2 URL schemes seen

- `sarkariresult.com`: `/{year}/{slug}/`, for example `/2026/bpsc-aedo-16-2026/`, `/2026/ibps-clerk-16th-august26/`. Slugs are hand typed and inconsistent (for example `bpsc-art-and-culture-dec206` is visibly a typo, `bob-hrm-rec-advt-2026-21`). Lifecycle updates (result, admit card) are usually new posts, not updates to the old URL.
- `sarkariresult.com.cm`: flat slugs at the root, for example `/bpsc-aedo-nov26/`, `/bihar-stet-2026/`, `/cisf-constable-driver-trade-test-dv-admit-card-2025/`. The same exam therefore appears under different URLs on the two sites.

### 1.3 Detail page template (from `/2026/bpsc-aedo-16-2026/`)

Order of sections, top to bottom:

1. H1 and "Name of Post", then "Post Date / Update" timestamp.
2. "Short Information" paragraph (who released it, application window, what is covered).
3. Header box with organisation, post name, advertisement number.
4. **Important Dates** (application start, fee last date, last date to apply, exam date, admit card).
5. **Application Fee** by category (General/BC/EWS, SC/ST/PH, female, biometric surcharge, payment modes).
6. **Age Limit** with "as on" date, min, max by gender, relaxation pointer.
7. **Vacancy Details** table: post name, total posts, eligibility. Then a **category-wise vacancy table** (UR, EWS, BC, EBC, BC female, SC, ST, total).
8. "How to fill the online form" generic checklist (documents, photo, signature, preview, fee, print).
9. **Some Useful Important Links** table: Apply Online, Download Notification, tools (resizer, age calculator), Telegram/WhatsApp, Official Website.
10. Mobile app promo, then 7 FAQs (start date, exam date, syllabus, notification PDF, last date, fee date, how to apply).

Facts on this page that matter for the design: the dates are plain text without an ISO value; the exam date is "As per Schedule"; the FAQ answers repeat the table values; the "Download Notification" link goes through the site's own button (the official link is the only authoritative one, so the new portal must link it directly and label it as official).

### 1.4 Internal linking and taxonomy

- Hub and spoke: homepage lists newest posts, category pages (`/admit-card/` etc.) list all of one type, and a keyword block links to evergreen landing pages (state pages like Bihar/UP/Delhi, qualification pages like "10th", "10+2").
- No consistent exam entity: each lifecycle event is a separate post, so link equity and freshness signals split across URLs.
- **[Inference]** Their strength is not design. It is volume, speed of publishing, and keyword match to the exact query ("<exam> admit card 2026").

---

## 2. How content is gathered and automated

### 2.1 What the reference sites most likely do

**[Inference]** The post structure (same section order every time, hand-typed slugs, typos, mixed capitalisation, "Before Exam" placeholders) points to staff reading each official notification and filling a WordPress template manually or semi-manually, with Telegram/WhatsApp channels and push notifications (iZooto on `.cm`, Larapush on the main site, both seen in the HTML) used to pull repeat visitors. I found no evidence of a public API, feed, or automation on the page. The robots.txt of the main site also publishes `feed_rss.xml`, which means content is distributed as RSS.

### 2.2 Official sources to monitor

Prefer primary sources, in this order:

| Layer | Examples | Notes |
|---|---|---|
| Central recruiting bodies | `ssc.gov.in`, `upsc.gov.in`, `ibps.in`, `rrbcdg.gov.in` and RRB regional sites, `joinindianarmy.nic.in`, `nta.ac.in`, `cbse.gov.in`, `drdo.gov.in`, `isro.gov.in` | Notices page + PDF. Most have "What's New" or "Notices" HTML lists. |
| State PSC / SSB | `bpsc.bihar.gov.in` (BPSC), `bssc.bihar.gov.in`, `uppsc.up.nic.in`, `mpesb.mp.gov.in`, `hssc.gov.in`, `hppsc.hp.gov.in` | Layouts differ per site. Each needs its own small adapter. |
| Aggregators run by government | `ncs.gov.in` (National Career Service), `employmentnews.gov.in` | Useful for cross-checks. Check terms of use before bulk reuse. |
| Result and admit card hosts | Exam body's own login portals | Link out only. Never copy candidate data. |
| Gazette and notification PDFs | e-Gazette, department notifications | Source of truth for age, fees, reservations. |

Rule: every published field must have a `source_url` pointing at an official domain (allow list of `.gov.in`, `.nic.in`, `.ac.in`, and a manually maintained list of exceptions such as `ibps.in`). A post with no official source URL cannot be approved.

### 2.3 Pipeline design (fits a zero-budget setup)

```
 [source registry]  ->  [fetcher]  ->  [change detector]  ->  [parser]  ->  [LLM extractor]
   YAML list of          HTTP GET +      hash of normalised     HTML/PDF       JSON schema,
   pages + RSS           robots check    text + link set        to text        Gemini Flash-Lite
                                                                                   |
 [published site] <- [static render] <- [approve gate] <- [validator + dedupe] <---+
```

1. **Source registry** (YAML): URL, type (html list, rss, pdf index), poll interval (15 to 60 min for top bodies, daily for the rest), CSS selector or adapter name, state, category.
2. **Fetcher**: respect `robots.txt`, identify the bot in the User-Agent, use conditional GET (`ETag`, `Last-Modified`), back off on 429/5xx, rate limit per host. Some government sites block non-Indian IPs or are slow, so keep a retry queue.
3. **Change detection**: store the normalised text hash and the set of links of each list page. A new link (especially a `.pdf`) or changed hash creates a `candidate` record. For PDF links also store the file's SHA-256, so a re-uploaded corrigendum is caught.
4. **Parsing**: HTML via `selectolax` or `BeautifulSoup`; PDFs via `pdfplumber` or `PyMuPDF`; scanned PDFs need OCR (Tesseract with Hindi language pack). Cut long notifications into the sections that contain dates, fees, age, vacancy, and eligibility before sending to the model (this keeps token use and quota low).
5. **LLM extraction** into a strict JSON schema (see 2.5). Use `response_mime_type=application/json` with a response schema, `temperature=0`. Ask the model to return `null` plus a quote of the supporting text for every field, never a guess.
6. **Deterministic validation** (no LLM): dates parse and are ordered (start <= last date), vacancy sum equals total, category columns sum to total, fee is an integer, age min < max, official URL is on the allow list, and every extracted number appears verbatim in the source text. A field failing the "appears in source" check is blanked and flagged.
7. **Dedupe**: key = (organisation, advertisement number, post name, year). Fall back to a fuzzy match on title plus date. Lifecycle events (admit card, result, answer key) attach to the same `exam` record rather than creating a new entity.
8. **Approval gate**: records enter `draft`. A human sees the source PDF next to the extracted fields, side by side, and approves. Auto-publish is only acceptable for low-risk event types after a trust period (for example "admit card released" notices where the data is just a title, date, and official link). Never auto-publish a vacancy count, fee, or last date.
9. **Render**: build static pages from approved JSON (see the architecture phase). Generate sitemap, RSS, JSON-LD, and OG image from the same record.
10. **Corrections log**: any edit after publishing writes a visible "Updated on <date>: <what changed>" line and bumps `dateModified`.

### 2.4 Free Gemini quota planning

Sudish reports a free key with roughly 20 requests/day for Flash and 500/day for Flash-Lite. Published limits change often and different third-party pages quote different numbers (one 2026 guide lists Flash 250/day and Flash-Lite 1,000/day, and another notes that Gemini 2.5 Flash requests get routed to newer models from 1 December 2026), so treat the account's own AI Studio rate-limit page as the truth and read the model name from config, never hard-code it. Sources: [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), [third-party free-tier summary](https://www.aifreeapi.com/en/posts/gemini-api-free-tier-rate-limits), [Firebase pricing note on 2.5 routing](https://firebase.google.com/docs/ai-logic/pricing?api=vertex).

Planning consequences at 500 calls/day on Flash-Lite:

- One extraction call per new notification (long PDF chunked into a single prompt where possible) gives capacity for several hundred new posts per day, far more than a human can approve. The real bottleneck is human review, not quota.
- Use Flash (20/day) only for hard cases: scanned PDFs after OCR, conflicting fields, or a second-opinion check on disputed numbers.
- Cache by source hash so a re-fetched unchanged file never costs a call. Keep a local queue that sleeps when the daily budget is exhausted.
- Keep a regex/rule-based fallback for the highest-value fields (dates in `dd/mm/yyyy`, "Advt. No.", vacancy totals) so the site still works when quota is gone.
- Free-tier data may be used by Google to improve products; **do not send candidate personal data**. Notifications are public documents, so this is acceptable.

### 2.5 Extraction schema (core fields)

```json
{
  "record_type": "job | admit_card | result | answer_key | syllabus | admission | certificate | notice",
  "organisation": {"name": "", "short": "", "official_site": ""},
  "exam_or_post_title": "",
  "advertisement_no": "",
  "state": "", "level": "central | state | psu | bank | defence | railway | university",
  "qualification_tags": ["10th", "12th", "graduate", "iti", "diploma", "btech"],
  "total_vacancies": 0,
  "posts": [{"name": "", "vacancies": 0, "eligibility": "", "pay_level": "", "category_split": {"UR":0,"EWS":0,"OBC":0,"SC":0,"ST":0}}],
  "dates": {"notification": "", "apply_start": "", "apply_end": "", "fee_last": "", "exam": "", "admit_card": "", "result": ""},
  "fee": [{"category": "", "amount_inr": 0}],
  "age": {"min": 0, "max": 0, "as_on": "", "relaxation_note": ""},
  "selection_stages": [""],
  "links": {"notification_pdf": "", "apply": "", "official_site": ""},
  "evidence": {"field_path": {"quote": "", "page": 0}},
  "confidence": {"field_path": 0.0},
  "source_urls": [""], "source_sha256": ""
}
```

### 2.6 Accuracy safeguards

Government job data affects people's money (fees) and eligibility. Minimum rules:

1. Official notification link on every page, above the fold, labelled "Official notification (source)".
2. Every critical figure (dates, fee, age, vacancies) has a `evidence.quote` stored. A reviewer sees the quote.
3. Two-person rule is not needed for a solo owner, but a 24-hour auto "stale data" check re-fetches the source and flags changes (corrigenda, extended dates).
4. "Last verified on" date shown on the page and in `dateModified`.
5. Visible disclaimer: not affiliated with any government body; verify at the official site. (The reference sites say the same.)
6. Expired jobs: set `validThrough`, change the banner to "Applications closed", and drop `JobPosting` markup, as Google requires (see 4.2).
7. Never publish login-gated data, roll numbers, or candidate information.

---

## 3. How ads are published on these sites

### 3.1 What is in the page source

| Page | Ad network seen | Publisher IDs seen | Ad units in static HTML |
|---|---|---|---|
| `sarkariresult.com` home | Google AdSense (`pagead2.googlesyndication.com/pagead/js/adsbygoogle.js`) | `ca-pub-9222595088627935` | 1 `<ins class="adsbygoogle">` (slot `3381840523`) |
| `sarkariresult.com` detail page | Google AdSense | `ca-pub-9222595088627935` and `ca-pub-8087523172772444` (two different publisher IDs on one page) | 4 ad units, `data-ad-format=auto` |
| `sarkariresult.com.cm` home | Google AdSense | `ca-pub-9762662687323163` | 1 ad unit (slot `7596594071`) |

Other third-party scripts: Cloudflare (Rocket Loader, Insights), **iZooto** web push (on `.cm`) and **Larapush** push popup (on the main site). I did not find Ezoic, Mediavine, Adsterra, Monetag, Taboola or Outbrain script tags in the static HTML. Dynamic injection after load could still add more, so this is a lower bound, not proof of absence.

Placement pattern observed on the detail page: ad units sit between the tables (after the intro, around the vacancy block, and before the links table), plus the push-notification prompt. Auto format ads are used, which lets AdSense choose size, which is one reason layout shift is common on these sites. **[Inference]** the second publisher ID may be a revenue share, a different account on a template, or a leftover; I cannot confirm which.

### 3.2 Revenue and approval facts

- AdSense approval is by site-level review. Common rejection reason shown to publishers is "Low value content" or "Your site doesn't yet meet the criteria of use in the Google publisher network". Community threads from Google's own AdSense forum show rewritten or aggregated content being rejected: [thread 1](https://support.google.com/adsense/thread/139861501/low-value-content-error-fix), [thread 2](https://support.google.com/adsense/thread/309387233/you-need-to-fix-some-issues-before-you-can-use-adsense-why-this-i-have-in-my-account). These are user-posted answers and not Google policy text, so treat them as evidence of what happens, not as the rule.
- There is no fixed minimum traffic for AdSense. Google reviews content quality, navigation, privacy policy, and ownership. Typical pre-approval needs: About, Contact, Privacy Policy, Disclaimer pages, a consistent set of original pages, and a custom domain.
- Revenue: **[Unverified, estimate]** Indian-audience AdSense RPM is low compared with US/UK traffic. Plan on single-digit US dollars or less per 1,000 pageviews and treat any higher number as upside. Do not promise Sudish a figure; set up analytics from day one and compute actual RPM after 4 to 8 weeks.
- Mediavine/Raptive-class networks have minimum traffic thresholds that a new site will not meet. Ezoic accepts smaller sites. Both add JavaScript weight, so evaluate only after the site passes Core Web Vitals.
- Adult/gambling-adjacent ad networks (the "Adsterra / popunder" class) lower trust and can conflict with AdSense policy if mixed. Not recommended for a site that wants Google trust.

### 3.3 Page-speed cost

Core Web Vitals "good" thresholds at the 75th percentile are LCP <= 2.5 s, INP <= 200 ms, CLS <= 0.1 ([web.dev/CWV summary via Publift](https://www.publift.com/blog/ultimate-guide-to-core-web-vitals-for-publishers), [corewebvitals.io](https://www.corewebvitals.io/core-web-vitals)). Auto-sized ads, push-notification prompts and late-loading scripts raise CLS and INP. Reference sites load 3 different tag families before content (AdSense, push SDK, Cloudflare).

### 3.4 A cleaner, policy-compliant layout

- Reserve fixed-height slots (`min-height` plus `aspect-ratio`) so ads never shift text. Do not use `data-ad-format=auto` in the content flow.
- Maximum 1 ad above the fold on mobile, and never before the answer summary. 3 to 4 ads for a long page, each clearly separated and labelled "Advertisement".
- No ad between a table label and its table, no ad that looks like a "Download" or "Apply" button, and no ad directly beside official links. This is both a trust issue and an AdSense deceptive-placement policy risk.
- Load ad scripts after first interaction or `requestIdleCallback`, lazy-load below-the-fold slots.
- No auto push-notification prompts on first visit. Ask only after the user taps "Get alerts" for a specific state or exam.
- Consent: show a consent banner for EU/UK users (Google's CMP) and keep a privacy policy that names AdSense and analytics cookies. India's DPDP Act also applies **[verify with counsel before launch]**.

### 3.5 Risk: scaled content abuse with AI-generated pages

Google's spam policy on scaled content abuse (introduced March 2024) covers many pages made mainly to manipulate rankings without helping users, whatever the method. Google's guidance on generative AI says using it to produce many pages without adding value may violate that policy ([Spam policies](https://developers.google.com/search/docs/essentials/spam-policies), [March 2024 announcement](https://developers.google.com/search/blog/2024/03/core-update-spam-policies), [Gen-AI content guidance](https://developers.google.com/search/docs/fundamentals/using-gen-ai-content)). The same material says AI use as such is not penalised.

What this means for a job-notification site:

- A page that only rewrites an official notification into a template adds little. To add value, include things the source does not: a plain-language eligibility check, a date timeline, a checklist of required documents, comparison with the previous cycle, previous cut-offs, and links to the right official page.
- Do not mass-generate thousands of near-identical "<exam> + <state> + <year>" pages. Build pages only when a real source event exists.
- Keep a human approval step and show the reviewer's name or editorial team on the page (E-E-A-T).
- Consider a short "What changed since the last notification" section produced from structured diffs, which is original and checkable.

---

## 4. SEO and GEO findings

### 4.1 What these sites rank for

Query patterns (head terms with year and event word): `<exam> result 2026`, `<exam> admit card 2026`, `<exam> answer key`, `<exam> online form 2026`, `<exam> syllabus`, `<state> sarkari result`, `<qualification> govt jobs` (10th, 12th, ITI, graduate), `sarkari result` itself, and the Hindi equivalents (`परिणाम`, `एडमिट कार्ड`, `सरकारी नौकरी`). The reference sites win mainly on three levers: speed of first publication, exact-match titles, and a huge number of pages with a daily-changing homepage.

### 4.2 Schema.org that fits

| Page type | Schema | Why / notes |
|---|---|---|
| Job notification | `JobPosting` (title, description, datePosted, validThrough, hiringOrganization, jobLocation, employmentType, identifier, baseSalary where stated, directApply false) | Official Google docs: [JobPosting](https://developers.google.com/search/docs/appearance/structured-data/job-posting). Markup must match visible content, an apply option must exist on the page, and expired jobs must set `validThrough` in the past or be removed, else a manual action is possible. A third-party aggregator can qualify as a "job content site", but only if it truly links to the apply path. |
| Exam dates | `Event` (name, startDate, endDate, location online/offline, organizer) | For exam, admit card and result dates. Event rich results are limited in Google, so use for entity clarity, not as a ranking promise. |
| Results / answer keys / news | `NewsArticle` or `Article` with `datePublished`, `dateModified`, `author`, `publisher` | Reference sites use NewsArticle (on `.cm`) and BlogPosting. |
| All pages | `BreadcrumbList`, `Organization`, `WebSite` + `SearchAction` | Standard. |
| Q&A blocks | `FAQPage` markup | Google restricts FAQ rich results to well-known authoritative government and health sites since August 2023 **[verify current status in Search Central]**. Keep FAQ as visible HTML anyway because it helps AI answers. |
| Tables | `Table` is not a Google rich result. Use semantic `<table>`, `<caption>`, `<th scope>`. | Easy for LLM parsers to read. |

Google's AI Overviews and AI Mode do not require special markup. A Google Search Central blog item in 2026 says AI features draw on the indexed entities that structured data produces, not raw JSON-LD at query time ([Search Engine Journal summary](https://www.searchenginejournal.com/google-shows-how-structured-data-reaches-ai-mode-answers/600308/)). Google's own guide says AEO and GEO are, from Google's side, still SEO ([AI optimization guide](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)).

### 4.3 Freshness, indexing and discovery

- **Google Indexing API**: the JobPosting documentation recommends the Indexing API over sitemaps for job URLs to get crawled sooner, and still recommends a sitemap for the whole site ([source](https://developers.google.com/search/docs/appearance/structured-data/job-posting)). This is allowed for JobPosting pages (and broadcast events); do not use it for result/admit card pages. Quota is limited (default 200 publish requests/day **[verify in the Indexing API quota page]**).
- **Sitemaps**: one sitemap per type (`jobs`, `results`, `admit-cards`, ...), `lastmod` set only when content really changes (Google uses `lastmod` for recrawl, per the same doc). Keep each file under 50,000 URLs or 50 MB.
- **News sitemap / Google News**: a news sitemap is optional and only for sites that Google News accepts. Results and notifications are news-like. Apply through Publisher Center only after the editorial pages, About, and author pages exist **[inference: acceptance not guaranteed]**.
- **IndexNow**: supported by Bing, Yandex and others, but not by Google. Cheap to add (one key file plus a POST), so use it for Bing/Copilot/DuckDuckGo-derived surfaces.
- **Google Discover / Top Stories**: both reward fresh, original, high-resolution-image, clickable but honest titles. Add a 1200 px+ image per post, set `max-image-preview:large`, and publish within minutes of the official release.
- **RSS/Atom feed** per category, plus WebSub optional.
- **Core Web Vitals**: a static site served from a CDN makes LCP < 2.5 s easy. Keep JavaScript under about 100 KB for the first load.

### 4.4 GEO / AEO (being cited by ChatGPT, Gemini, Perplexity, AI Overviews)

Evidence-based points:

1. **Answer-first block** at the top of every page: 2 to 3 sentences with the organisation, post, total vacancies, last date, official link. LLM retrieval favours pages whose lead states the fact plainly. Same block feeds the meta description.
2. **Facts in HTML tables** with labelled rows (Last date, Fee, Age limit, Vacancies). Make them server-rendered HTML; one 2026 benchmark found citation-winning sites all served SSR HTML ([dev.to summary](https://dev.to/geopulse_research/how-ecommerce-growth-sites-earn-chatgpt-search-citations-2026-18gg)). Single-page apps that render in the browser can be invisible to some crawlers.
3. **Cite official sources** by name and URL in the page. This gives models a trust path and users a way to verify.
4. **Let AI search bots crawl**: allow `OAI-SearchBot`, `PerplexityBot`, `Googlebot`, `Bingbot`, and `Google-Extended` decisions are separate (Google-Extended affects Gemini training/grounding use, not Search ranking). OpenAI says blocking OAI-SearchBot keeps a site out of ChatGPT search answers ([source summary](https://seomatic.ai/resources/ai-search-seo-checklist)).
5. **Entity clarity**: one canonical page per exam (`/exams/bpsc-aedo/`) that lists all events (notification, admit card, result) with a timeline. This is the page an AI should cite; it avoids the reference sites' split-URL problem.
6. **Dates**: show absolute dates in ISO-friendly form (`31 December 2026`) next to "Updated: <date>".
7. **llms.txt**: cheap to add, but the evidence says it does not help. Otterly saw 84 llms.txt requests out of 62,000+ AI bot visits in 90 days ([summary](https://hansvangent.substack.com/p/geo-isnt-one-channel-what-otterlys)), an Ahrefs log study found most valid llms.txt files unused ([summary](https://www.marketer-ux.com/en/artikel/geo-mythen-chatgpt-ki-sichtbarkeit)), and Google's guidance explicitly does not require it. Add it only as a low-cost extra (30 minutes) and do not count it in the plan.
8. **Schema**: Otterly reports Google AI Overviews citations rose after schema rollout while other engines did not move ([summary](https://hansvangent.substack.com/p/geo-isnt-one-channel-what-otterlys)). A single experiment, so treat as directional.
9. **Measure**: Google announced new Search Console reporting for AI search ([Google blog](https://developers.google.com/search/blog/2026/12/the-ai-search-conversation)). Track referrals from `chatgpt.com`, `perplexity.ai`, `gemini.google.com` in analytics.

### 4.5 E-E-A-T and trust

Add: named editorial team page with real people, About page that states the review process, corrections policy, contact details, a "How we verify" page, privacy policy, disclaimer. Show "Verified from official notification: <link>" on every post. These are also the things AdSense reviewers look for.

### 4.6 Hindi + English bilingual strategy

- Use separate URLs per language: `/hi/...` and `/en/...` (or `hi.` subdomain), with `hreflang` pairs and `x-default`. Do not auto-translate on the client.
- Most queries for this niche are Hindi or Hinglish. Build Hindi page templates first with human-checked Hindi labels (Important Dates = महत्वपूर्ण तिथियाँ, Application Fee = आवेदन शुल्क, Age Limit = आयु सीमा, Vacancy = रिक्तियाँ).
- Let the LLM draft Hindi text from the structured JSON, but keep numbers and names copied from the JSON, never re-generated.
- Use `lang="hi"` on the HTML element, a Devanagari web font with `font-display: swap` and subsetting to protect LCP.

---

## 5. Legal and originality

- **Copyright**: the reference pages' wording is copyrighted. Do not copy their text, table arrangements as a whole, or images. Facts (dates, fees, vacancy counts) are not copyrightable, but the expression is. Write from the official notification only, in your own words and structure.
- **Government documents**: reuse of government notifications is generally allowed for information purposes in India, but terms differ per site. Link to the PDF instead of hosting a copy, and read each site's "Terms / Copyright Policy" before storing copies **[verify per source; not legal advice]**.
- **Trademark**: "Sarkari Result" is a competitor brand. The `.cm` site states that trademark applications (Nos. 6921399 in Class 35 and 6921398 in Class 41) were "accepted and advertised"; this is a claim on that page that I did not verify in the Indian Trade Marks Registry. Whatever its status, do not use "Sarkari Result", "SarkariResult", its logo, its colour scheme, or its tagline in your brand, domain, meta tags, or keyword stuffing. Choose a distinct name and domain and run a Trade Marks Registry search plus domain check before buying.
- **Misrepresentation**: do not use government emblems or imply official status. Show "Not a government website" in the footer. The Emblem and Names Act and the State Emblem of India rules restrict use of the national emblem **[verify with counsel]**.
- **Scraping etiquette**: read robots.txt of each source, set a descriptive User-Agent, throttle to a few requests per minute per host, cache aggressively.
- **Privacy**: no collection of candidate identities. Alerts by email/WhatsApp/Telegram require consent and opt-out under the DPDP Act **[verify]**.

---

## 6. Key recommendations that carry into the next phases

1. Build a **static, bilingual site** (fast, server-rendered HTML), with an exam entity page plus lifecycle events attached to it.
2. Keep a **human-approved pipeline**: fetch, change-detect, extract with Flash-Lite, validate, approve, publish.
3. Publish **JobPosting + BreadcrumbList + Article/NewsArticle (+ Event for dates)** from the same JSON record, with an answer-first block and semantic tables.
4. Use **AdSense with fixed-height slots** after approval, with 1 ad above the fold at most and no push-popup on first visit.
5. Launch only with real, original value per page, or the site risks scaled-content-abuse treatment and AdSense "low value content" rejection.
6. Choose an **original brand name**; do not use "Sarkari Result".

## Sources

- Reference pages inspected: https://sarkariresult.com.cm/ , https://www.sarkariresult.com/ , https://www.sarkariresult.com/2026/bpsc-aedo-16-2026/ , https://www.sarkariresult.com/robots.txt , https://www.sarkariresult.com/sitemap_index.xml
- Google JobPosting docs: https://developers.google.com/search/docs/appearance/structured-data/job-posting
- Google spam policies: https://developers.google.com/search/docs/essentials/spam-policies
- Google March 2024 core update and spam policies: https://developers.google.com/search/blog/2024/03/core-update-spam-policies
- Google guidance on generative AI content: https://developers.google.com/search/docs/fundamentals/using-gen-ai-content
- Google AI optimization guide: https://developers.google.com/search/docs/fundamentals/ai-optimization-guide
- Google blog, AI search conversation: https://developers.google.com/search/blog/2026/12/the-ai-search-conversation
- Search Engine Journal on structured data in AI Mode: https://www.searchenginejournal.com/google-shows-how-structured-data-reaches-ai-mode-answers/600308/
- AdSense community threads: https://support.google.com/adsense/thread/139861501/low-value-content-error-fix , https://support.google.com/adsense/thread/309387233/you-need-to-fix-some-issues-before-you-can-use-adsense-why-this-i-have-in-my-account
- Core Web Vitals: https://www.publift.com/blog/ultimate-guide-to-core-web-vitals-for-publishers , https://www.corewebvitals.io/core-web-vitals
- llms.txt evidence: https://hansvangent.substack.com/p/geo-isnt-one-channel-what-otterlys , https://www.marketer-ux.com/en/artikel/geo-mythen-chatgpt-ki-sichtbarkeit , https://limy.ai/blog/llms-txt-in-2026-the-full-guide
- ChatGPT/AI search checklist: https://seomatic.ai/resources/ai-search-seo-checklist
- Gemini API limits: https://ai.google.dev/gemini-api/docs/rate-limits , https://www.aifreeapi.com/en/posts/gemini-api-free-tier-rate-limits , https://firebase.google.com/docs/ai-logic/pricing?api=vertex

Content was rephrased for compliance with licensing restrictions.
