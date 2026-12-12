// Playwright test for /find/: filters, date window, sort, shareable URL and clear. Serves dist/ with astro preview on 4323 unless FILTER_BASE is set.
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
const cfg = JSON.parse(readFileSync('config/site.json', 'utf8'));
const basePath = cfg.targets[cfg.target].base.replace(/\/$/, '');
let BASE = process.env.FILTER_BASE;
let server = null;
if (!BASE) {
  BASE = `http://127.0.0.1:4323${basePath}`;
  server = spawn(process.execPath, ['node_modules/astro/astro.js', 'preview', '--host', '127.0.0.1', '--port', '4323'], { stdio: 'ignore' });
  for (let i = 0; i < 40; i++) { try { if ((await fetch(BASE + '/')).ok) break; } catch { /* not up yet */ } await new Promise((r) => setTimeout(r, 500)); }
}
const idx = await (await fetch(BASE + '/jobs-index.json')).json();
const states = {};
for (const r of idx.items) if (r[3]) states[r[3]] = (states[r[3]] || 0) + 1;
const state = Object.entries(states).sort((a, b) => b[1] - a[1])[0][0];
const qual = idx.items.flatMap((r) => r[5])[0];

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
let failed = 0;
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); if (!ok) failed++; };
try {
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  const ready = async () => page.waitForSelector('html[data-find-ready="1"]');
  const total = async () => { const t = await page.textContent('#result-count'); return +t.match(/^(\d+)/)[1]; };
  await page.goto(BASE + '/find/', { waitUntil: 'load' }); await ready();
  const all = await total();
  check(all === idx.items.length, `unfiltered count ${all} equals index rows ${idx.items.length}`);

  await page.selectOption('#f-state', state);
  const byState = await total();
  check(byState === states[state] && byState < all, `state=${state} narrows ${all} to ${byState}`);
  check(new URL(page.url()).searchParams.get('state') === state, 'URL query has state');
  check(byState > 30 || !(await page.isVisible('#more')), `Show more is hidden when all ${byState} rows are shown`);

  await page.selectOption('#f-qual', qual);
  const byQual = await total();
  check(byQual <= byState, `qualification=${qual} narrows or keeps (${byQual} <= ${byState})`);

  await page.selectOption('#f-state', '');
  const qualOnly = await total();
  check(qualOnly > 0 && qualOnly < all, `qualification=${qual} alone narrows ${all} to ${qualOnly}`);
  await page.selectOption('#f-qual', '');
  await page.selectOption('#f-window', 'month');
  const month = await total();
  await page.selectOption('#f-window', 'week');
  const week = await total();
  check(month <= all && week <= month, `date window: week ${week} <= month ${month} <= all ${all}`);
  await page.selectOption('#f-window', '');

  await page.selectOption('#f-sort', 'date');
  const ends = await page.$$eval('#results li', (lis) => lis.map((l) => l.dataset.end).filter(Boolean));
  const sorted = ends.every((d, i) => i === 0 || ends[i - 1] <= d);
  check(ends.length > 1 && sorted, `sort by last date is ascending over ${ends.length} dated rows shown`);

  await page.selectOption('#f-state', state);
  await page.selectOption('#f-sort', 'vac');
  const url = page.url();
  await page.goto(url, { waitUntil: 'load' }); await ready();
  check((await page.inputValue('#f-state')) === state && (await page.inputValue('#f-sort')) === 'vac' && (await total()) === states[state], 'reloading the shared URL restores the same filters and count');

  await page.goto(BASE + `/find/?state=${state}&qual=${qual}&dept=zzz`, { waitUntil: 'load' }); await ready();
  check((await page.inputValue('#f-dept')) === '', 'unknown query value is ignored');

  await page.click('#f-clear');
  check((await total()) === all && new URL(page.url()).search === '', 'clear filters restores the full count and clean URL');

  await page.goto(BASE + '/find/?state=' + state, { waitUntil: 'load' }); await ready();
  await page.selectOption('#f-dept', 'railway');
  const none = await total();
  if (none === 0) check(await page.isVisible('#no-match'), 'empty result shows the no-match message');
  else console.log('SKIP no-match check (railway has results)');
} finally {
  await browser.close();
  if (server) server.kill();
}
console.log(failed ? `FILTER TESTS FAILED (${failed})` : 'FILTER TESTS OK');
process.exit(failed ? 1 : 0);
