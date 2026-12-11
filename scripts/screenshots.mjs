// Screenshots at 375 / 768 / 1280 plus theme behaviour checks, using playwright-core with the local Chrome.
// Serves dist/ with `astro preview` on port 4322 unless SHOT_BASE is set. Run `npm run build` first.
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, readdirSync } from 'node:fs';

const cfg = JSON.parse(readFileSync('config/site.json', 'utf8'));
const basePath = cfg.targets[cfg.target].base.replace(/\/$/, '');
let BASE = process.env.SHOT_BASE;
let server = null;
if (!BASE) {
  BASE = `http://127.0.0.1:4322${basePath}`;
  server = spawn(process.execPath, ['node_modules/astro/astro.js', 'preview', '--host', '127.0.0.1', '--port', '4322'], { stdio: 'ignore' });
  for (let i = 0; i < 40; i++) {
    try { if ((await fetch(BASE + '/')).ok) break; } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 500));
  }
}
const idx = await (await fetch(BASE + '/jobs-index.json')).json();
const byState = {};
for (const r of idx.items) if (r[3]) byState[r[3]] = (byState[r[3]] || 0) + 1;
const topState = Object.entries(byState).sort((a, b) => b[1] - a[1])[0][0];
const richest = [...idx.items].sort((a, b) => b[8] - a[8])[0][0];
const pages = [['home', '/'], ['listing', '/jobs/'], ['filter', `/find/?state=${topState}&sort=date`], ['detail', `/exams/${richest}/`]];
const sizes = [[375, 812], [768, 1024], [1280, 900]];
const out = 'docs/screens';
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
let failed = 0;
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); if (!ok) failed++; };
const isLight = (rgb) => { const [r, g, b] = rgb.match(/\d+/g).map(Number); return (0.2126 * r + 0.7152 * g + 0.0722 * b) > 200; };

try {
  // Screenshots (light default) and layout checks.
  for (const [w, h] of sizes) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h } });
    const page = await ctx.newPage();
    for (const [name, p] of pages) {
      await page.goto(BASE + p, { waitUntil: 'load' });
      if (p.startsWith('/find/')) await page.waitForSelector('html[data-find-ready="1"]');
      await page.screenshot({ path: `${out}/${name}-${w}.png`, fullPage: true });
      if (w === 375) {
        const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        check(over <= 0, `no horizontal scroll at 375 on ${p} (overflow ${over}px)`);
      }
      const small = await page.evaluate(() => {
        const bad = [];
        for (const el of document.querySelectorAll('body *')) {
          if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
          const cs = getComputedStyle(el);
          if (cs.display === 'none' || cs.visibility === 'hidden') continue;
          if (parseFloat(cs.fontSize) < 14) bad.push(`${el.tagName}.${el.className}:${cs.fontSize}`);
        }
        return bad;
      });
      check(small.length === 0, `no text under 14px on ${p} at ${w}${small.length ? ' ' + small.slice(0, 3).join(',') : ''}`);
    }
    if (w === 375) {
      await page.goto(BASE + '/', { waitUntil: 'load' });
      const bodyPx = await page.evaluate(() => parseFloat(getComputedStyle(document.body).fontSize));
      check(bodyPx >= 17, `body font size ${bodyPx}px >= 17`);
    }
    await ctx.close();
  }

  // Dark OS preference, empty localStorage: must render light.
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
    const page = await ctx.newPage();
    await page.goto(BASE + '/', { waitUntil: 'load' });
    const theme = await page.evaluate(() => document.documentElement.dataset.theme ?? null);
    const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    check(theme === null && isLight(bg), `dark OS preference renders light (data-theme=${theme}, background ${bg})`);
    check((await page.getAttribute('#theme-toggle', 'aria-pressed')) === 'false', 'toggle aria-pressed=false by default');
    await ctx.close();
  }

  // Toggle persists across reload, and data-theme is already set at DOMContentLoaded (head script, before first paint).
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, colorScheme: 'dark' });
    await ctx.addInitScript(() => {
      document.addEventListener('DOMContentLoaded', () => { window.__themeAtDCL = document.documentElement.dataset.theme ?? null; });
    });
    const page = await ctx.newPage();
    await page.goto(BASE + '/', { waitUntil: 'load' });
    await page.click('#theme-toggle');
    check((await page.getAttribute('#theme-toggle', 'aria-pressed')) === 'true', 'toggle sets aria-pressed=true');
    await page.reload({ waitUntil: 'load' });
    const stored = await page.evaluate(() => localStorage.getItem('theme'));
    const theme = await page.evaluate(() => document.documentElement.dataset.theme ?? null);
    const atDcl = await page.evaluate(() => window.__themeAtDCL);
    const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    check(stored === 'dark' && theme === 'dark' && atDcl === 'dark' && !isLight(bg), `dark persists after reload without flash (stored=${stored}, at DOMContentLoaded=${atDcl}, bg ${bg})`);
    await page.screenshot({ path: `${out}/home-dark-1280.png`, fullPage: true });
    await page.click('#theme-toggle');
    await page.reload({ waitUntil: 'load' });
    check((await page.evaluate(() => document.documentElement.dataset.theme ?? null)) === null, 'toggling back to light persists after reload');
    await ctx.close();
  }
} finally {
  await browser.close();
  if (server) server.kill();
}
console.log(failed ? `SCREENSHOT CHECKS FAILED (${failed})` : 'SCREENSHOT CHECKS OK');
process.exit(failed ? 1 : 0);
