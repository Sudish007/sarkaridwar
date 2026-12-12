// Builds two static mock directions from real homepage data and screenshots them (docs only, not part of the site build).
import { readFileSync, writeFileSync } from 'node:fs';
import { chromium } from 'playwright-core';
const D = JSON.parse(readFileSync('docs/directions-src/data.json', 'utf8'));
const idx = JSON.parse(readFileSync(process.env.TEMP + '/idx.json', 'utf8')).items;
const pub = Object.fromEntries(idx.map((r) => [r[0], r[9]]));
const kindOfBox = { 'Latest Jobs': 'Job', 'Results': 'Result', 'Admit Cards': 'Admit card', 'Police and Defence Jobs': 'Job', 'PSU and Research Jobs': 'Job', 'State-wise Jobs': 'Job', 'Documents and Certificates': 'Guide' };
const fmt = (s) => { if (!s) return ''; const d = new Date(s + 'T00:00:00Z'); return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', timeZone: 'UTC' }); };
const seen = new Set(); const feed = [];
for (const b of D.boxes) for (const it of b.items) {
  if (seen.has(it.h) || !kindOfBox[b.label] || b.label === 'Documents and Certificates') continue; seen.add(it.h);
  const id = it.h.split('/').filter(Boolean).pop();
  feed.push({ ...it, kind: kindOfBox[b.label], date: fmt(pub[id]) });
}
const closed = (i) => /closed/i.test(i.b);
const rank = (i) => (closed(i) ? 2 : /closing/i.test(i.b) ? 0 : 1);
const open = feed.filter((i) => !closed(i));
const closing = feed.filter((i) => /closing/i.test(i.b));
const counts = {}; for (const i of feed) counts[i.kind] = (counts[i.kind] || 0) + 1;
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const pill = (b) => !b ? '' : `<span class="pill ${/closing/i.test(b) ? 'warn' : /closed/i.test(b) ? 'off' : 'ok'}">${esc(b)}</span>`;
const fonts = `@font-face{font-family:Inter;src:url(inter.woff2) format('woff2');font-weight:100 900;font-display:swap}
@font-face{font-family:"Noto Sans Devanagari";src:url(deva.woff2) format('woff2');font-weight:400;unicode-range:U+0900-097F;font-display:swap}`;
const base = (acc, accBg) => `${fonts}
:root{--paper:#fafaf9;--surface:#fff;--ink:#16181d;--muted:#555b66;--line:#e3e3df;--acc:${acc};--accbg:${accBg};--ok:#12633f;--warn:#8a4b00;--off:#5c6068;font-size:17px}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:400 1rem/1.55 Inter,"Noto Sans Devanagari",system-ui,sans-serif;font-feature-settings:"cv11","ss03","tnum"}
a{color:inherit;text-decoration:none}.w{width:min(100% - 2rem,72rem);margin-inline:auto}
header{background:var(--surface);border-bottom:1px solid var(--line)}header .w{display:flex;align-items:center;gap:1.25rem;min-height:60px;flex-wrap:wrap;padding-block:.4rem}
.logo{font-weight:700;font-size:1.25rem;letter-spacing:-.02em}.logo b{color:var(--acc)}
nav.m{display:flex;gap:1.1rem;font-weight:500;color:var(--muted);overflow-x:auto}nav.m a{padding:.5rem 0;white-space:nowrap}nav.m a.on{color:var(--ink);box-shadow:inset 0 -2px var(--acc)}
.s{margin-left:auto;border:1px solid var(--line);border-radius:6px;padding:.45rem .75rem;min-width:15rem;color:var(--muted);background:var(--paper)}
.pill{font-size:.8125rem;font-weight:600;padding:.05rem .5rem;border-radius:4px;white-space:nowrap;border:1px solid currentColor}.pill.ok{color:var(--ok)}.pill.warn{color:var(--warn)}.pill.off{color:var(--off);border-color:var(--line)}
.k{font-size:.8125rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
footer{border-top:1px solid var(--line);margin-top:3rem;padding-block:1.5rem;color:var(--muted);font-size:.9375rem}
@media(max-width:700px){.s{min-width:0;flex:1 1 100%;margin:0}}`;
// Direction A: feed-first
const tabs = ['All', ...Object.keys(counts)].map((k, i) => `<a class="${i ? '' : 'on'}">${k === 'All' ? `All <i>${feed.length}</i>` : `${k}s <i>${counts[k]}</i>`}</a>`).join('');
const row = (i) => `<li><span class="d">${i.date}</span><div class="t"><a>${esc(i.t)}</a><div class="meta"><span class="k">${i.kind}</span><span>${esc(i.o)}</span></div></div>${pill(i.b)}</li>`;
const A = `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><style>${base('#2b3fb5', '#eef0fb')}
.hero{padding-block:1.6rem 1rem}.hero h1{font-size:clamp(1.5rem,1.2rem+1.4vw,2.1rem);line-height:1.2;letter-spacing:-.02em;margin:0 0 .35rem;font-weight:700}.hero p{margin:0;color:var(--muted);max-width:60ch}
.tabs{display:flex;gap:1.25rem;border-bottom:1px solid var(--line);overflow-x:auto;margin-top:.5rem}.tabs a{padding:.6rem 0;font-weight:500;color:var(--muted);white-space:nowrap}.tabs a.on{color:var(--ink);box-shadow:inset 0 -2px var(--acc)}.tabs i{font-style:normal;color:var(--muted);font-weight:400}
.g{display:grid;gap:2rem;grid-template-columns:minmax(0,1fr) 20rem;margin-top:.5rem}@media(max-width:900px){.g{grid-template-columns:1fr}}
ul.f{list-style:none;margin:0;padding:0}ul.f li{display:grid;grid-template-columns:3.5rem minmax(0,1fr) auto;gap:.9rem;padding:.8rem 0;border-bottom:1px solid var(--line);align-items:start}
.d{color:var(--muted);font-size:.9375rem;padding-top:.1rem}.t>a{font-weight:600;line-height:1.35;display:block}.t>a:hover{color:var(--acc)}.meta{display:flex;gap:.75rem;color:var(--muted);font-size:.9375rem;margin-top:.15rem}
@media(max-width:700px){ul.f li{grid-template-columns:minmax(0,1fr) auto}.d{display:none}.meta::after{content:"";}}
aside .box{border-left:3px solid var(--acc);padding:.2rem 0 .2rem 1rem;margin-top:1.4rem}aside h2{font-size:.8125rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0 0 .5rem}
aside li{list-style:none;padding:.45rem 0;border-bottom:1px solid var(--line)}aside ul{margin:0;padding:0}aside li a{font-weight:500;line-height:1.35;display:block}aside li small{color:var(--warn);font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:.4rem}.chips a{border:1px solid var(--line);background:var(--surface);border-radius:6px;padding:.25rem .65rem;font-size:.9375rem}
.more{display:inline-block;margin:1rem 0;color:var(--acc);font-weight:600}</style>
<header><div class=w><a class=logo>Sarkari<b>Dwar</b></a><nav class=m><a class=on>Home</a><a>Jobs</a><a>Results</a><a>Admit cards</a><a>Answer keys</a><a>Find</a></nav><div class=s>Search jobs, results, admit cards</div></div></header>
<main class=w><section class=hero><h1>Government notices, checked and dated.</h1><p>${feed.length} live notices from official sources. Open items first, each with its last-verified date.</p></section>
<div class=tabs>${tabs}</div><div class=g><section><ul class=f>${[...open, ...feed.filter(closed)].slice(0, 14).map(row).join('')}</ul><a class=more>All notices &rarr;</a></section>
<aside><div class=box><h2>Closing soon</h2><ul>${closing.slice(0, 5).map((i) => `<li><a>${esc(i.t)}</a><small>${esc(i.b)}</small></li>`).join('')}</ul></div>
<div class=box><h2>Browse</h2><div class=chips>${D.chips.filter((c) => !/\(0\)/.test(c)).map((c) => `<a>${esc(c)}</a>`).join('')}</div></div></aside></div></main>
<footer><div class=w>SarkariDwar is an independent site and not a government website. Data last verified 12 Dec 2026.</div></footer>`;
// Direction B: ledger panels
const panel = (title, items, n = 6) => `<section class=p><header2><h2>${title}</h2></header2><ul>${items.slice(0, n).map((i) => `<li><a>${esc(i.t)}</a><div class=meta><span>${esc(i.o)}</span>${pill(i.b)}</div></li>`).join('')}</ul><a class=more>View all &rarr;</a></section>`;
const by = (k) => open.filter((i) => i.kind === k);
const B = `<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><style>${base('#0f5c4d', '#e9f2ef')}
.top{padding-block:1.4rem .6rem}.top h1{font-size:clamp(1.5rem,1.2rem+1.4vw,2.1rem);line-height:1.2;letter-spacing:-.02em;margin:0 0 .3rem}.top p{margin:0;color:var(--muted)}
.bento{display:grid;grid-template-columns:repeat(12,1fr);gap:1rem;margin-top:1rem}.p{grid-column:span 4;background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:1rem 1.1rem;display:flex;flex-direction:column}
.p.wide{grid-column:span 8}.p.full{grid-column:span 12}@media(max-width:1000px){.p,.p.wide{grid-column:span 6}}@media(max-width:700px){.bento{display:block}.p{margin-bottom:1rem}}
.p h2{font-size:.8125rem;letter-spacing:.06em;text-transform:uppercase;color:var(--acc);margin:0 0 .5rem;padding-bottom:.5rem;border-bottom:2px solid var(--acc)}header2{display:block}
.p ul{margin:0;padding:0;list-style:none;flex:1}.p li{padding:.55rem 0;border-bottom:1px solid var(--line)}.p li:last-child{border:0}.p li a{font-weight:600;line-height:1.35;display:block}.meta{display:flex;gap:.6rem;align-items:center;justify-content:space-between;color:var(--muted);font-size:.9375rem;margin-top:.15rem}
.more{color:var(--acc);font-weight:600;margin-top:.6rem}.wide ul{columns:2;column-gap:2rem}@media(max-width:700px){.wide ul{columns:1}}.wide li{break-inside:avoid}
.soon{margin-top:1rem;color:var(--muted);font-size:.9375rem}</style>
<header><div class=w><a class=logo>Sarkari<b>Dwar</b></a><nav class=m><a class=on>Home</a><a>Jobs</a><a>Results</a><a>Admit cards</a><a>Answer keys</a><a>Find</a></nav><div class=s>Search jobs, results, admit cards</div></div></header>
<main class=w><section class=top><h1>Government notices, checked and dated.</h1><p>${feed.length} live notices from official sources. Open items first.</p></section>
<div class=bento>${panel('Closing soon', closing, 6).replace('class=p', 'class="p wide"')}${panel('Latest jobs', by('Job').filter((i) => !closing.includes(i)), 6)}${panel('Results', by('Result'), 6)}${panel('Admit cards', by('Admit card'), 6)}${panel('Police and defence', open.filter((i) => /police|constable|defence|cisf|ssc/i.test(i.t + i.o)), 6)}</div>
<p class=soon>Admissions, syllabus, scholarships and yojana appear here once notices pass our checks.</p></main>
<footer><div class=w>SarkariDwar is an independent site and not a government website. Data last verified 12 Dec 2026.</div></footer>`;
writeFileSync('docs/directions-src/A-feed.html', A); writeFileSync('docs/directions-src/B-ledger.html', B);
const br = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
for (const [n, f] of [['A-feed', 'A-feed.html'], ['B-ledger', 'B-ledger.html']]) for (const [w, h] of [[375, 812], [1280, 900]]) {
  const p = await (await br.newContext({ viewport: { width: w, height: h } })).newPage();
  await p.goto('file:///' + process.cwd().replace(/\\/g, '/') + '/docs/directions-src/' + f); await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: `docs/screens/directions/${n}-${w}.png`, fullPage: true });
  console.log(n, w, await p.evaluate(() => [document.documentElement.scrollHeight, document.documentElement.scrollWidth]));
}
await br.close();
