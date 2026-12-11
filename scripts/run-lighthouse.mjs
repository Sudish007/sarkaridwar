// Lighthouse mobile run against the local preview server (npm run preview must be running).
// Fails (exit 1) under the design.md budgets: performance 90, accessibility 95, SEO 95, best practices 90.
// Pages served with a noindex robots meta (empty hubs, by design) fail Lighthouse's is-crawlable audit
// on purpose, so the SEO budget is not applied to them; their score is still reported.
import lighthouse from 'lighthouse';
import * as chromeLauncher from 'chrome-launcher';
import { mkdirSync, writeFileSync } from 'node:fs';

const BASE = process.env.LH_BASE || 'http://127.0.0.1:4321';
const PAGES = (process.env.LH_PAGES || '/,/jobs/,/admit-cards/,/exams/upsc-nda-na-exam-i-2027/,/exams/upsc-cds-exam-i-2027/,/exams/upsc-cisf-ac-exe-ldce-2027/,/search/,/about/').split(',');
const BUDGET = { performance: 90, accessibility: 95, seo: 95, 'best-practices': 90 };
const chromePath = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

const chrome = await chromeLauncher.launch({ chromePath, chromeFlags: ['--headless=new', '--no-sandbox'] });
const rows = [];
let failed = false;
try {
  for (const p of PAGES) {
    const html = await (await fetch(BASE + p)).text();
    const noindex = /<meta name="robots" content="noindex/.test(html);
    const r = await lighthouse(BASE + p, { port: chrome.port, output: 'json', logLevel: 'error', formFactor: 'mobile', onlyCategories: Object.keys(BUDGET) });
    const c = r.lhr.categories;
    const a = r.lhr.audits;
    const row = {
      page: p,
      noindexByDesign: noindex,
      performance: Math.round(c.performance.score * 100),
      accessibility: Math.round(c.accessibility.score * 100),
      seo: Math.round(c.seo.score * 100),
      bestPractices: Math.round(c['best-practices'].score * 100),
      LCP_ms: Math.round(a['largest-contentful-paint'].numericValue),
      CLS: +a['cumulative-layout-shift'].numericValue.toFixed(3),
      TBT_ms: Math.round(a['total-blocking-time'].numericValue),
      FCP_ms: Math.round(a['first-contentful-paint'].numericValue),
      failingAudits: Object.values(a)
        .filter((x) => x.score !== null && x.score < 0.9 && (x.scoreDisplayMode === 'binary' || x.scoreDisplayMode === 'numeric'))
        .map((x) => `${x.id}: ${x.title}`),
    };
    for (const k of Object.keys(BUDGET)) {
      if (k === 'seo' && noindex) continue;
      if (row[k === 'best-practices' ? 'bestPractices' : k] < BUDGET[k]) failed = true;
    }
    rows.push(row);
  }
} finally {
  await chrome.kill();
}
mkdirSync('docs/evidence', { recursive: true });
writeFileSync('docs/evidence/lighthouse-mobile.json', JSON.stringify({ ranAt: new Date().toISOString(), base: BASE, formFactor: 'mobile', budget: BUDGET, rows }, null, 2) + '\n');
for (const r of rows) {
  console.log(`${r.page} perf=${r.performance} a11y=${r.accessibility} seo=${r.seo}${r.noindexByDesign ? ' (noindex by design)' : ''} bp=${r.bestPractices} LCP=${r.LCP_ms}ms CLS=${r.CLS} TBT=${r.TBT_ms}ms`);
  if (r.failingAudits.length) console.log('   audits under 0.9:', r.failingAudits.join(' | '));
}
console.log(failed ? 'LIGHTHOUSE BUDGET FAILED' : 'LIGHTHOUSE BUDGET OK');
process.exit(failed ? 1 : 0);
