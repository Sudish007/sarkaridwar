# UI research and direction decision (phases 1 and 2)

Branch `ui-premium-2026`. Written 12 Dec 2026. No site code was changed in this step.

## 1. Problem, from Sudish's feedback and the BEFORE screenshots

BEFORE shots (live site, Playwright, Chrome): `docs/screens/before/{home,listing}-{375,768,1280,1440}.png`. Home page heights: 11,218 px at 375, 7,894 at 768, 5,816 at 1280 and 1440. The 1440 render equals 1280 because the wrapper is capped at 62rem, so wide screens waste both margins.

| Observed on the live site | Cause in code | Consequence |
|---|---|---|
| Category boxes of unequal height in a 3-column grid leave white gaps (see Admissions/Syllabus/Scholarships row next to a tall Police box) | `.boxes` grid, `Box.astro` renders every box with its own item count | Ragged layout, wasted space |
| Four boxes read "None published yet" with a full-width View more button | `Box.astro` renders the empty state and the button regardless of item count | Empty boxes take a full row |
| Chip row with many `(0)` chips | `browseChips()` returns zero-count chips | Dead links, noise |
| Saturated blue, green, purple, pink, teal, red title bars; zebra-tinted rows; 10 `--cat-*` hues in `global.css` | Per-category colour tokens | Reads as childish, no single brand colour |
| Titles cut mid-sentence ("...of 03...", "Draughtsman 'B' and...") and many Closed items in latest lists; near-duplicate CSBC Bihar rows | Title truncated in `shortTitle`; no open-first ordering in the boxes feeding Latest | Low scan value |
| Very large View more buttons | `.more` styled as full-width button | Visual weight on a low-value action |
| Page is tall and monotonous | 11 boxes of the same shape, 15 rows each | Hard to find anything |

## 2. Research

Sources fetched and read this session are marked **[read]**. Reference sites marked **[observed]** are public pages whose patterns I describe from familiarity; I did not re-fetch them in this step, so treat details as design inspiration, not quotations.

### 2.1 Readability and scanning

- **Line length.** Baymard: optimal body line length is 50 to 75 characters; WCAG 1.4.8 says 80 or fewer; they suggest `max-width` of about 70ch. **[read]** https://baymard.com/blog/line-length-readability
  - Apply: article and detail prose stays at 68ch (already in `--measure`). Lists are not prose; row width can be wider but titles wrap to 2 lines, never cut.
- **Scanning.** NN/g: users scan, they do not read; unformatted text produces the F-pattern, which makes people miss content to the right. Antidotes are strong first words, short lines and clear structure. **[read]** https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/
  - Apply: one left-aligned column of titles with the date in a fixed left column and the status pill at the right edge. Titles start with the distinguishing words (organisation, post), not "Recruitment to the posts of".
- **Type scale.** GOV.UK Frontend v6 raised the small-screen type scale; its scale runs 16px up to 80px, uses tabular numbers for comparable figures, never justifies body text, and uses bold sparingly. **[read]** https://design-system.service.gov.uk/styles/font-override-classes/
  - Apply: base 17px (16px minimum for meta), `font-feature-settings: "tnum"` on the date column, no justified text, bold only for titles.
- **Contrast.** WCAG 2.2 SC 1.4.3 requires 4.5:1 for text under 18pt (24px) or 14pt bold (18.5px), 3:1 for large text; SC 1.4.6 (AAA) uses 7:1. WCAG notes that thin fonts can render fainter than their nominal colour, so aim above the minimum. **[read]** https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
  - Apply: target AAA (7:1) for body, links and pills, not just AA. The chosen palette below measures 7.45 to 17.0.
- **Fonts and layout shift.** web.dev: `font-display: swap` shows text soonest but can shift layout; reduce the shift with `size-adjust` on the fallback face, or deliver the font early. **[read]** https://web.dev/articles/font-best-practices
  - Apply: self-host, preload the Latin file, `font-display: swap`, a metric-matched fallback `@font-face` for Inter (`size-adjust`, `ascent-override`) so CLS stays at the current 0.
- **Masonry.** CSS Grid Lanes (`display: grid-lanes`, formerly masonry) is specified and only in Safari Technology Preview and recent Safari builds per WebKit's post; support elsewhere is not general. **[read]** https://webkit.org/blog/17660/introducing-css-grid-lanes/ and https://webkit.org/blog/16026/css-masonry-syntax/
  - Decision: do not build on masonry. JS masonry also reorders reading and tab order, and adds client script to a zero-JS site. Gaps are removed by construction (see 4).

### 2.2 Reference designs and what to borrow

All **[observed]** unless noted.

| Reference | What it does well | Borrow | Do not borrow |
|---|---|---|---|
| Hacker News (news.ycombinator.com) | One dense list, rank and meta on a second line, no decoration, fast to scan | Single feed, 2-line rows (title, then meta), no per-row ornament | Tiny type; HN's 13px meta fails our 16px rule |
| Google News | Clear card hierarchy, one source label per item, relative time | Source label before time in meta line, relative freshness | Large images (we have none) |
| gov.uk / GOV.UK Design System **[read]** | Plain type, tabular numbers, strict spacing scale, accent used only for links and focus | Spacing scale, tabular figures, left-aligned text, focus style | Black and yellow brand; keep our own accent |
| Naukri / Indeed | Job rows with a consistent set of facts and a prominent status; a filter rail beside results | Consistent row anatomy, right-hand pill for status or deadline, filter chips above the list | Heavy cards per job and promoted-listing blocks |
| Linear / Stripe docs | Near-monochrome, one strong accent, hairline borders, generous but not wasteful spacing, restrained type weights | Hairline borders, one accent, no gradient, no shadow, small caps-style section labels | Marketing hero art, animated gradients (Sudish: no gradients, no glow) |
| Indian news portals (e.g. Amar Ujala, Dainik Jagran, NDTV Hindi) | Dense lead-plus-list layout, Devanagari headlines at large sizes, category tabs | Category tab strip with counts, Hindi headlines at full size | Ad-driven clutter, red and multicolour category stripes |

### 2.3 Typography for English and Devanagari

- **Inter** (variable, OFL) for Latin. Tabular figures, strong at 16 to 18px, free to self-host. `inter.woff2` (Latin subset, 48 KB) used in the mocks came from `@fontsource-variable/inter`.
- **Noto Sans Devanagari** (OFL) for Hindi. Subset file used in the mocks is 50 KB (`noto-sans-devanagari-devanagari-400-normal.woff2` from `@fontsource/noto-sans-devanagari`). Use `unicode-range: U+0900-097F` so Hindi pages download it and English pages do not.
- Pairing: Noto Sans Devanagari has taller glyphs than Inter at the same size, so the current 88% `size-adjust` on `DevaFit` is a hack that shrinks text. Sudish said never shrink text to fit. Replace with a normal 100% face and set Devanagari `line-height` 1.7 (matras need room). To be checked visually in phase 3.
- Weights: 400 body, 500 nav, 600 titles, 700 wordmark and h1. Total budget: Inter variable (one file) plus Noto 400/600 subset, under 150 KB, preloaded Latin only.
- Fallback stack: `Inter, "Noto Sans Devanagari", system-ui, sans-serif`.

### 2.4 Density and scannability rules to adopt

1. Row anatomy: `date | title (2 lines max, wraps, never cut) + meta line (kind, organisation) | status pill`. Row height about 64 to 80 px; at 1280 about 11 rows per screen versus about 6 today.
2. Status as text pill with a 1px border, colour only for state (open green, closing amber, closed grey). Colour never carries meaning alone: the pill always has text.
3. Left accent rule (3px) on side-rail sections instead of full coloured title bars.
4. Open and closing items first; Closed items sorted last and visually quieter, or hidden in lists labelled "Latest".
5. Empty categories and zero-count chips are not rendered. One line of text tells users what is coming.
6. Tap targets 44px minimum (rows and tabs satisfy this with padding).
7. View more becomes a text link, 16px semi-bold, accent colour.
8. Wide-screen: container 72rem with a 20rem right rail; below 900px the rail drops under the feed.

### 2.5 Dark mode

Optional only. Light is the default and stays so (Sudish's rule). Keep the existing toggle and `data-theme="dark"` token set, rebuilt on the new neutral palette. Dark text must also meet 7:1 for body. No work needed on dark in phase 3 beyond token mapping.

### 2.6 Palette principle

Neutral warm-grey paper, near-black ink, one accent hue, three semantic state colours (ok, warning, off). Category colour tokens (`--cat-*`) are removed; categories are told apart by text labels. No gradient, no shadow, no glow, no icons that suggest AI.

## 3. Two visual directions

Static mocks rendered from the live data (49 real notices scraped from the homepage, dates from `jobs-index.json`). Source and generator: `docs/directions-src/` (`build.mjs`, `A-feed.html`, `B-ledger.html`, `data.json`). Screenshots in `docs/screens/directions/`:

| Direction | 375 | 1280 |
|---|---|---|
| A, Feed | `A-feed-375.png` | `A-feed-1280.png` |
| B, Ledger | `B-ledger-375.png` | `B-ledger-1280.png` |

**A, Feed.** White header with text wordmark, tab strip with live counts (All, Jobs, Results, Admit cards; zero categories omitted), one chronological row list with date column and status pill, right rail with "Closing soon" and "Browse" using a 3px left accent rule. Accent indigo `#2b3fb5`.

**B, Ledger.** Same chrome, but the body is a 12-column grid of hairline panels (Closing soon wide, Latest jobs, Results, Admit cards, Police and defence), six rows per panel, "View all" text links, empty categories reduced to one sentence. Accent deep green `#0f5c4d`.

Mock caveat: A's list shows open jobs first, so Results and Admit card items do not appear in its first 14 rows. The real build will interleave all kinds by date and give the tabs the filter role.

## 4. Decision: Direction A (Feed) with indigo `#2b3fb5`

Reasons:

1. **It removes the reported problem by construction.** B's 1280 mock reproduces Sudish's complaint: the "Closing soon" panel has one item and stretches to the height of its neighbour, leaving a 500 px empty block, and the Police panel has a blank tail. Panels of different content length cannot be aligned without padding or hiding data. A has one column of rows, so no cell can be taller than its content.
2. **Scannability.** A gives one scan path (date, then title, then status). B asks the eye to choose among four or five columns of similar-looking lists, the monotony Sudish noted. A is the Hacker News and Naukri pattern with better type.
3. **Length.** At 375 px A is 2,900 px tall against B's 4,052 px, and A's 1280 page is 1,738 px against the live site's 5,816 px.
4. **Taste fit.** A has no boxed panels, which reads as editorial and "coder": hairlines, one accent, text pills. B's bordered cards are closer to the dashboard look.
5. **Category discovery is kept.** The sarkariresult pattern Sudish liked (find a type fast) survives as the tab strip with counts, plus the Browse chips (non-zero only) in the rail.
6. **Cost.** Fewer components: the feed row replaces `Box`, `Tile` and 10 category colour tokens.

B's good ideas to keep: a "Closing soon" block on top (as A's rail item; on mobile it should move above the feed as a 3-item strip) and 6-row caps on collection pages.

### Open points and documented defaults

| Point | Default chosen | Why |
|---|---|---|
| Font family | Inter (variable) plus Noto Sans Devanagari, both self-hosted, Latin and Devanagari subsets, preloaded Latin, `swap` plus metric-matched fallback | Section 2.1 and 2.3; no CDN request, no layout shift |
| Accent hue | Indigo `#2b3fb5` | One strong accent; 8.46:1 on white, 8.10:1 on `#fafaf9`, 7.45:1 on its tint `#eef0fb` (computed with the WCAG formula). Cool and sober, distinct from the earlier saffron, and does not clash with green and amber status colours |
| Homepage structure | Feed-first with tab strip and right rail, not boxes | Section 4 |
| Neutrals | paper `#fafaf9`, surface `#ffffff`, ink `#16181d` (17.0:1), muted `#555b66` (6.54:1), line `#e3e3df` | Warm neutral, no tint on whites |
| State colours | ok `#12633f` (7.29:1), warning `#8a4b00` (6.80:1), off `#5c6068` (6.31:1) on white | Text always accompanies colour |
| Dark mode | Kept, optional, light default | Standing rule |
| Hindi size | No 88% shrink; Devanagari at 100% with line-height 1.7 | Never shrink text |

Note: muted `#555b66` is 6.54:1, which meets AA with margin but not 7:1; phase 3 should darken it to about `#4a505b` for AAA body-size meta text.

## 5. Phase 3 hand-off (not done here)

- Replace `Box.astro`, `Tile.astro` and the `.boxes`/`.tiles` CSS with a `FeedRow` component and a tab strip; drop all `--cat-*` tokens.
- `facets.ts`: drop zero-count chips and empty categories; sort open first, Closed last; dedupe near-identical titles (same org plus same first 6 words).
- Remove title truncation in lists; allow two-line wrap; shorten by removing boilerplate prefixes ("Recruitment to the posts of") instead of cutting the end.
- Self-host fonts under `public/fonts/`, add preload, fallback face; remove `DevaFit` 88% rule.
- Re-run `test:contrast`, Lighthouse and screenshots, and update `docs/verification.md`.

## 6. What was run

- Live site screenshots: Playwright (`playwright-core` with local Chrome) at 375, 768, 1280 and 1440 for `/` and `/jobs/`, saved to `docs/screens/before/`.
- Data scrape of the live home page boxes, chips and tiles with Playwright; `jobs-index.json` fetched with curl.
- `node docs/directions-src/build.mjs`: renders the two mocks and screenshots them at 375 and 1280 (no horizontal overflow: scrollWidth equals viewport width in all four).
- Contrast ratios computed with the WCAG relative-luminance formula in node.
- No build, no pytest and no Lighthouse run: no site code changed.
