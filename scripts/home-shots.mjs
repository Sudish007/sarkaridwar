// Home screenshots at 4 widths plus layout checks. Usage: node scripts/home-shots.mjs before|after. Run `npm run build` first.
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync } from 'node:fs';
const prefix = process.argv[2] || 'after';
const cfg = JSON.parse(readFileSync('config/site.json', 'utf8'));
const basePath = cfg.targets[cfg.target].base.replace(/\/$/, '');
const BASE = `http://127.0.0.1:4324${basePath}`;
const server = spawn(process.execPath, ['node_modules/astro/astro.js', 'preview', '--host', '127.0.0.1', '--port', '4324'], { stdio: 'ignore' });
for (let i = 0; i < 40; i++) { try { if ((await fetch(BASE + '/')).ok) break; } catch {} await new Promise((r) => setTimeout(r, 500)); }
mkdirSync('docs/screens', { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
let failed = 0;
const check = (ok, msg) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); if (!ok) failed++; };
try {
  for (const w of [375, 768, 1280, 1440]) {
    const page = await (await browser.newContext({ viewport: { width: w, height: 900 } })).newPage();
    await page.goto(BASE + '/', { waitUntil: 'load' });
    try { await page.screenshot({ path: `docs/screens/${prefix}-${w}.png`, fullPage: true }); } catch (e) { if (e.code !== 'EBUSY') throw e; await page.screenshot({ path: `docs/screens/${prefix}-${w}-new.png`, fullPage: true }); console.log(`WARN ${prefix}-${w}.png locked, wrote -new`); }
    const h = await page.evaluate(() => document.documentElement.scrollHeight);
    console.log(`${prefix} ${w}: page height ${h}px`);
    if (prefix !== 'after') continue;
    const r = await page.evaluate(() => {
      const tiles = [...document.querySelectorAll('.tile')].map((t) => t.getBoundingClientRect());
      const boxes = [...document.querySelectorAll('.box')].map((b) => ({ dup: (() => { const ts = [...b.querySelectorAll('li > a')].map((a) => a.textContent.trim().toLowerCase()); return ts.length !== new Set(ts).size; })(), r: b.getBoundingClientRect(), n: b.querySelectorAll('li').length, closed: [...b.querySelectorAll('.pill')].some((p) => /closed/i.test(p.textContent)) }));
      const top = (a) => Math.round(a.top);
      const rowsOf = (list) => { const m = {}; list.forEach((x) => { (m[top(x.r || x)] ??= []).push(x.r || x); }); return Object.values(m); };
      const rowsB = rowsOf(boxes);
      const tileRows = rowsOf(tiles);
      return {
        tiles: tiles.length, tileCols: tileRows[0]?.length, tileH: [...new Set(tiles.map((t) => Math.round(t.height)))],
        boxes: boxes.length, minItems: Math.min(...boxes.map((b) => b.n)), anyClosed: boxes.some((b) => b.closed),
        boxRowSizes: rowsB.map((r) => r.length), equalH: rowsB.every((r) => new Set(r.map((x) => Math.round(x.height))).size === 1),
        zeroChip: /\(0\)/.test(document.body.innerText), overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        emptyBox: boxes.some((b) => b.n === 0), dupTitle: boxes.some((b) => b.dup), none: /None published/i.test(document.body.innerText), deva: [...document.querySelectorAll('.box li a, .tile-title')].some((a) => /[\u0900-\u097f]/.test(a.textContent)),
      };
    });
    console.log(JSON.stringify(r));
    check(r.tiles >= 1 && r.minItems >= 4 && !r.emptyBox && !r.none && !r.zeroChip && !r.anyClosed && !r.dupTitle && !r.deva && r.equalH && r.overflow <= 0, `home layout at ${w}`);
  }
} finally { await browser.close(); server.kill(); }
process.exit(failed ? 1 : 0);

