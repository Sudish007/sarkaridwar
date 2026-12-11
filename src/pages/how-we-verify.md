---
layout: ../layouts/Prose.astro
title: How we verify
description: How SarkariDwar collects, checks and dates each notification.
path: /how-we-verify/
---
1. **Source.** We read notifications only from official government websites (domains ending in gov.in, nic.in or ac.in, plus a short reviewed list of exceptions).
2. **Extraction.** Software reads the notification text. It may use an AI model or fixed text rules. Either way it must quote the exact words behind every date, fee, age limit and vacancy number.
3. **Automatic checks.** A check rejects any value whose quote is not found, word for word, in the source text, or whose number or date does not appear in its own quote. Rejected values are removed, not guessed.
4. **Review.** A person reviews the record next to its quotes before it is published. Pages say whether the review is complete or still pending.
5. **Dating.** "Last verified" is the date we last compared the page with the official source. Status labels such as "Open" are calculated when the site is built, so confirm on the official site.
6. **Corrections.** If an official notice changes, we add a dated line on the page. See [Corrections](../corrections/).

Each exam page ends with an "Evidence" section that shows the quoted source text and the PDF page.
