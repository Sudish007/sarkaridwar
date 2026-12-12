// WCAG contrast check for the colour tokens in src/styles/global.css (light and dark).
// Text pairs need 4.5:1. Accent colours used for borders and icons need 3:1 against the surfaces they sit on.
import { readFileSync } from 'node:fs';

const css = readFileSync('src/styles/global.css', 'utf8');
const block = (start) => {
  const i = css.indexOf(start);
  if (i < 0) throw new Error(`block not found: ${start}`);
  return css.slice(i, css.indexOf('}', i));
};
const tokens = (b) => Object.fromEntries([...b.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\b/g)].map((m) => [m[1], m[2]]));
const light = tokens(block(':root {'));
const dark = { ...light, ...tokens(block(':root[data-theme="dark"]')) };

const lum = (hex) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

const cats = ['job', 'result', 'admit', 'key', 'admission', 'other'];
const text = [ // [foreground, background]
  ['ink', 'paper'], ['ink', 'surface'], ['muted', 'paper'], ['muted', 'surface'], ['muted', 'off-bg'], ['ink', 'off-bg'],
  ['accent', 'paper'], ['accent', 'surface'], ['accent', 'accent-tint'], ['accent-ink', 'accent'], ['ink', 'accent-tint'],
  ['ok', 'ok-bg'], ['warn', 'warn-bg'], ['off', 'off-bg'], ['ink', 'warn-bg'], ['danger', 'danger-bg'],
  ['ok', 'paper'], ['ok', 'surface'], ['danger', 'surface'], ['warn', 'surface'], ['off', 'surface'],
  ...cats.flatMap((c) => [['ink', `k-${c}-bg`], [`k-${c}-ink`, `k-${c}-bg`], [`k-${c}-ink`, 'paper'], [`k-${c}-ink`, 'surface']]),
];
const graphic = [ // dots, rules and focus rings
  ['focus', 'paper'], ['focus', 'surface'],
  ...cats.flatMap((c) => [[`k-${c}`, 'paper'], [`k-${c}`, 'surface'], [`k-${c}`, `k-${c}-bg`]]),
];let failed = 0;
for (const [name, t] of [['light', light], ['dark', dark]]) {
  for (const [list, min] of [[text, 4.5], [graphic, 3]]) {
    for (const [fg, bg] of list) {
      if (!t[fg] || !t[bg]) { console.log(`FAIL ${name}: missing token ${!t[fg] ? fg : bg}`); failed++; continue; }
      const r = ratio(t[fg], t[bg]);
      if (r < min) { console.log(`FAIL ${name}: ${fg} ${t[fg]} on ${bg} ${t[bg]} = ${r.toFixed(2)} (need ${min})`); failed++; }
    }
  }
  const accents = cats.map((c) => t[`k-${c}`]);
  if (new Set(accents).size !== cats.length) { console.log(`FAIL ${name}: kind markers are not distinct`); failed++; }
  console.log(`${name}: checked ${text.length} text pairs (>= 4.5) and ${graphic.length} graphic pairs (>= 3)`);
}
if (failed) { console.log(`CONTRAST FAILED (${failed})`); process.exit(1); }
console.log('CONTRAST OK');
