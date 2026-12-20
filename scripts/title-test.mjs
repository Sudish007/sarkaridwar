// Unit checks for src/lib/title.ts (node runs .ts with type stripping). Exit 1 on failure.
import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { displayTitle, titleKey, stripDeva } from '../src/lib/title.ts';

let fails = 0;
const eq = (name, got, want) => { if (got !== want) { fails++; console.error(`FAIL ${name}\n  got:  ${got}\n  want: ${want}`); } else console.log(`ok   ${name}`); };
const ok = (name, cond, info = '') => { if (!cond) { fails++; console.error(`FAIL ${name} ${info}`); } else console.log(`ok   ${name}`); };

const T = 'Assistant Section Officer in Central Secretariat';
eq('Home / Careers crumb', displayTitle(`${T} Home / Careers`), T);
eq('portal text', displayTitle(`${T} (The online application portal (https://x.gov.in) shall be live shortly.)`), T);
eq('Important Notice lead-in', displayTitle(`Important Notice: ${T}`), T);
eq('Advertisement No. lead-in', displayTitle(`Advertisement No. ICMR/Rectt/01/2026 - ${T}`), T);
eq('Advt. No. lead-in', displayTitle(`Advt. No. 01/2026: ${T}`), T);
eq('Regarding', displayTitle(`Regarding ${T}`), T);
eq('Recruitment to the posts of', displayTitle(`Recruitment to the posts of ${T}`), T);
eq('Recruitment of', displayTitle(`Recruitment of ${T}`), T);
eq('Information regarding', displayTitle(`Information regarding ${T}`), T);
eq('Notice for', displayTitle(`Notice for ${T}`), T);
eq('Advertisement (Adv. No. ...)', displayTitle(`Advertisement (Adv. No. ICMR/Rectt/CHAMP/01/2026-RPCell) for ${T}`), T);
eq('Advt. No. with parentheses', displayTitle(`Advt. No. (01/2026) - ${T}`), T);
eq('trailing - Reg.', displayTitle(`${T} - Reg.`), T);
eq('capitalised first letter', displayTitle(`regarding ${T.toLowerCase()}`), T.toLowerCase().replace(/^./, (c) => c.toUpperCase()));
eq('no boilerplate unchanged', displayTitle(T), T);
eq('whitespace collapsed', displayTitle(`  Junior   Engineer \n posts  in Railways `), 'Junior Engineer posts in Railways');
eq('short remainder keeps cleaned original', displayTitle('Recruitment to the posts of Director Home / Careers'), 'Recruitment to the posts of Director');
eq('ALL-CAPS to sentence case, acronyms kept', displayTitle('NOTICE TO THE CANDIDATES FOR PROVISIONAL PHYSICAL MEASUREMENT TEST (PMT) FOR THE POST OF FOREST GUARD'), 'Notice to the candidates for provisional physical measurement test (PMT) for the post of forest guard');
eq('mixed case untouched', displayTitle('Junior Engineer posts in SSC and Railways'), 'Junior Engineer posts in SSC and Railways');
eq('Results: lead-in stripped', displayTitle('Results: Written Examination Results for Shortlisting of Candidates'), 'Written Examination Results for Shortlisting of Candidates');
eq('trailing full stop trimmed', displayTitle('Written Examination for Junior Engineer posts.'), 'Written Examination for Junior Engineer posts');
const hi = '\u0938\u0939\u093e\u092f\u0915 \u0905\u0927\u093f\u0915\u093e\u0930\u0940 \u092d\u0930\u094d\u0924\u0940 \u0905\u0927\u093f\u0938\u0942\u091a\u0928\u093e 2026';
eq('Hindi-only unchanged', displayTitle(hi), hi);

const long = 'Recruitment to the posts of ' + 'Technical Assistant and Senior Research Fellow in the Department of Atomic Energy and allied units '.repeat(4).trim();
const lr = displayTitle(long);
ok('long title not truncated', lr.length > 200 && !/\u2026|\.\.\.$/.test(lr) && long.endsWith(lr.slice(-20)));

eq('bilingual group and repeated year', stripDeva('Combined Graduate Level Examination, 2025 (Tier-I) 2025 (\u0938\u0902\u092f\u0941\u0915\u094d\u0924 \u0938\u094d\u0928\u093e\u0924\u0915 \u0938\u094d\u0924\u0930 \u092a\u0930\u0940\u0915\u094d\u0937\u093e-I)'), 'Combined Graduate Level Examination, 2025 (Tier-I)');
const dir = fileURLToPath(new URL('../data/exams/', import.meta.url));
const titles = readdirSync(dir).filter((f) => f.endsWith('.json')).map((f) => JSON.parse(readFileSync(dir + f, 'utf8')).title_en);
for (const t of titles) {
  const r = displayTitle(t);
  if (/\u2026|\.\.\.$/.test(r) && !/\u2026|\.\.\.$/.test(t)) { fails++; console.error('FAIL ellipsis added: ' + t); }
  if (r.length < t.length * 0.3 && r.length < 12) { fails++; console.error('FAIL over-stripped: ' + t + ' -> ' + r); }
}
ok('no real title gets an ellipsis or over-stripping', true);

const a = titles.find((t) => /^Recruitment to the posts of .{12,}Home \/ Careers/i.test(t));
const b = titles.find((t) => /^Advertisement \(Adv\. No\./i.test(t));
const c = titles.find((t) => /^Advertisement No\. .* - .*\(The online application portal/i.test(t));
ok('found 3 real titles', !!(a && b && c), JSON.stringify({ a, b, c }));
if (a) eq('real: Recruitment to the posts of', displayTitle(a), a.replace(/^Recruitment to the posts of /i, '').replace(/\s*Home \/ Careers\.?$/i, '').replace(/^./, (x) => x.toUpperCase()));
if (b) {
  const r = displayTitle(b);
  ok('real: Advertisement (Adv. No.) stripped', !/Adv\. No\./i.test(r) && /^\d+ \(three\) posts of Scientist-C/.test(r), r);
}
if (c) eq('real: Advertisement No. + portal', displayTitle(c), 'Scientist-D (Non-Medical) at ICMR-NIRBI, Kolkata');

eq('titleKey ignores org and advert numbers',
  titleKey('Advt. No. 01/2026: Constable in ICMR', 'icmr'), titleKey('Advt. No. 05/2026: Constable in ICMR', 'ICMR'));
ok('titleKey lower-case', titleKey('Junior Engineer') === 'junior engineer');

if (fails) { console.error(`${fails} failure(s)`); process.exit(1); }
console.log('title tests passed');
