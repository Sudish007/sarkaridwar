---
layout: ../layouts/Prose.astro
title: How we verify
description: How SarkariDwar collects, checks and dates each notification, and what "auto-published" means.
path: /how-we-verify/
---
1. **Source.** We read notices only from official government websites (domains ending in gov.in, nic.in or ac.in, plus a short reviewed list of exceptions) whose robots.txt and terms allow it. Some notices are entered by hand.
2. **Extraction.** Software reads the notice text. It may use an AI model or fixed text rules. Either way it must quote the exact words behind every date, fee, age limit and vacancy number.
3. **Automatic checks.** A check rejects any value whose quote is not found, word for word, in the source text, or whose number or date does not appear in its own quote. Rejected values are removed, not guessed. Further checks reject impossible dates, links that do not load, text copied too closely from the source, and entries with too little verified detail.
4. **Publishing.** An entry that passes every check is published automatically, usually within hours of the official notice. Pages show the label "Auto-published from the official notice, not yet editor reviewed" until a person has reviewed the record. Entries that fail a check are held back, not published.
5. **Kinds.** Each entry is one of eight kinds: job, admit card, result, answer key, syllabus, admission, scholarship or yojana (scheme). Job pages show dates, fee, age limit and vacancies when the notice states them. Other kinds show only the facts the notice gives and a link to the official page.
6. **Dating.** "Last verified" is the date we last compared the page with the official source. "Last updated" appears when we changed the page after publishing. Status labels such as "Open" are calculated when the site is built, so confirm on the official site.
7. **Corrections.** If an official notice changes, we update the page and add a dated line. See [Corrections](../corrections/).

Each page ends with an "Evidence" section that shows the quoted source text and, for PDFs, the page.

**How the home page is built.** The coloured tiles at the top are picked by software from the data: open jobs that are newest, closing within 7 days, or have the most posts. Each box below lists the 15 newest entries of its kind or filter. "New" means we first published the entry in the last 3 days. Nothing is placed or ranked by payment.
