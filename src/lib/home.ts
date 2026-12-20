// Home page view-model: hot tiles and the packed 3-column section boxes. Derived from data/exams and data/guides only.
import { kindOf, displayKind, isRecruit, isHindi, daysUntil, buildDate, istDay, DAY, guides, href, isClosed, type Exam, type Kind } from './data';
import { latestRows, status, DEPTS } from './facets';
import { KINDS } from './kinds';
import { displayTitle } from './title';

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
/** "12 Jan", with the year only when it is not the build year. */
export function shortDate(iso?: string | null): string {
  if (!iso) return '';
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  const cy = new Date(istDay(buildDate)).getUTCFullYear();
  return `${d} ${MON[m - 1]}${y === cy ? '' : ' ' + y}`;
}
const TAIL_WORDS = /^(?:of|for|the|and|to|in|at|on|a|an|with|by|under|regarding|-|\u2013|&|,)$/i;
/** Cuts at a word boundary at or below max characters; adds an ellipsis only when something was cut. */
export function clip(s: string, max: number): string {
  s = s.replace(/\s+/g, ' ').trim();
  if (s.length <= max) return s;
  const words = s.slice(0, max + 1).split(' ');
  words.pop(); // the last word may be partial
  while (words.length > 1 && TAIL_WORDS.test(words[words.length - 1].replace(/[,:;]+$/, ''))) words.pop();
  return words.join(' ').replace(/[\s,:;(\-\u2013]+$/, '') + '\u2026';
}
/** Removes Devanagari runs from bilingual titles and tidies the punctuation left behind. */
export function stripDeva(s: string): string {
  return s.replace(/[\u0900-\u097f][\u0900-\u097f\s,.:;()\u2013\-'"]*/g, ' ').replace(/\s+/g, ' ').replace(/\(\s*\)/g, '').replace(/[\s,:;(\-\u2013|/]+$/, '').replace(/^[\s,:;)\-\u2013|/]+/, '').trim();
}
const LEAD = /^(?:important\s+notice|notice|information\s+regarding|regarding|results?|(?:notice\s+)?regarding\s+recruitment\s+of|recruitment\s+of|for\s+selection\s+(?:of|to)(?:\s+the\s+post\s+of)?|release\s+of\s+admit\s+card\s+for|(?:the\s+)?city\s+of\s+examination(?:\s*,?\s*(?:and\s+)?admission\s+certificate)?(?:\s+for)?(?:\s+the\s+candidates\s+of)?|written examination results? for shortlisting of candidates for)\s*[:\-\u2013]?\s*/i;
/** "Org + post or exam + year", at most 48 characters, never cut inside a word. */
export function tileTitle(e: Exam): string {
  let s = stripDeva(displayTitle(e.title_en)) || displayTitle(e.title_en);
  for (let i = 0; i < 3; i++) s = s.replace(LEAD, '');
  const post = s.match(/posts?\s+of\s+([^,(:.;]+)/i) ?? s.match(/selection\s+(?:of|to)\s+(?:the\s+)?(?:posts?\s+of\s+)?([^,(:.;]+)/i);
  let body = (post ? post[1] : s).replace(/\s*\(.*$/, '').replace(/\s+in\s+.*$/, '').trim() || s;
  const org = e.org.short;
  body = body.charAt(0).toUpperCase() + body.slice(1);
  if (!body.toLowerCase().includes(org.toLowerCase())) body = `${org} ${body}`;
  const year = (e.title_en.match(/\b(20\d\d)\b/) ?? [])[1];
  if (year && !body.includes(year)) body += ` ${year}`;
  return clip(body, 48);
}
const num = (n: number) => n.toLocaleString('en-IN');
/** Short state of a notice: Last date or Notified, as a quiet line. */
export function metaLine(e: Exam): string {
  const end = e.dates.apply_end;
  if (end && (kindOf(e) === 'job' || kindOf(e) === 'admission') && daysUntil(end) >= 0) return `${e.org.short} \u00b7 Last date ${shortDate(end)}`;
  return `${e.org.short} \u00b7 ${shortDate(e.first_published)}`;
}

export type Tile = { e: Exam; kind: Kind; cls: string; title: string; fact: string; pill: { cls: string; text: string }; href: string };
function fact(e: Exam, kind: Kind): string {
  const end = e.dates.apply_end;
  const open = end && daysUntil(end) >= 0 && (kind === 'job' || kind === 'admission');
  if (kind === 'job' || kind === 'admission') {
    const parts: string[] = [];
    if (e.total_vacancies) parts.push(`${num(e.total_vacancies)} posts`);
    parts.push(open ? `Last date ${shortDate(end)}` : `Notified ${shortDate(e.first_published)}`);
    return parts.join(' \u00b7 ');
  }
  const word = kind === 'result' ? 'Result out' : kind === 'admit-card' ? 'Admit card out' : kind === 'answer-key' ? 'Answer key out' : KINDS[kind].singular;
  return `${word} \u00b7 ${shortDate(e.first_published)}`;
}
/** Hottest current items, one per organisation, mixed across kinds. Fewer than 8 qualify: fewer tiles (never filler). A row of 4 is kept whole. */
export function hotTiles(max = 8): Tile[] {
  const today = istDay(buildDate);
  const scored = latestRows().map((r) => r.e).filter((e) => !isHindi(e.title_en)).map((e) => {
    const dk = displayKind(e);
    if (dk.kind === 'job' && !isRecruit(e)) return null;
    if (dk.kind === 'syllabus') return null;
    const age = Math.max(0, Math.round((today - istDay(new Date(e.first_published))) / DAY));
    const recency = Math.max(0, 14 - age);
    let score = recency;
    if (dk.kind === 'job') {
      const end = e.dates.apply_end;
      score += 30 + Math.min(30, Math.log10((e.total_vacancies ?? 0) + 1) * 10);
      if (end) { const n = daysUntil(end); if (n >= 0 && n <= 7) score += 25; else if (n >= 0) score += 8; }
    } else if (dk.kind === 'result' || dk.kind === 'admit-card') score += 24 + (dk.label === 'Update' ? -8 : 0);
    else score += 12;
    return { e, kind: dk.kind, score };
  }).filter((x): x is { e: Exam; kind: Kind; score: number } => !!x).sort((a, b) => b.score - a.score || b.e.first_published.localeCompare(a.e.first_published));
  const orgs = new Set<string>(), perKind: Record<string, number> = {}, out: Tile[] = [];
  for (const x of scored) {
    const org = x.e.org.short.toLowerCase();
    if (orgs.has(org) || (perKind[x.kind] ?? 0) >= 4) continue;
    orgs.add(org); perKind[x.kind] = (perKind[x.kind] ?? 0) + 1;
    const st = status(x.e);
    out.push({ e: x.e, kind: x.kind, cls: KINDS[x.kind].cls, title: tileTitle(x.e), fact: fact(x.e, x.kind), pill: st.text ? { cls: st.cls, text: st.text } : { cls: 'none', text: KINDS[x.kind].singular }, href: href(`/exams/${x.e.id}/`) });
    if (out.length === max) break;
  }
  // Keep full rows: 4 or more tiles trim to a multiple of 4 (2 columns on mobile and 4 on tablet and desktop); 3 trims to 2.
  const keep = out.length >= 8 ? 8 : out.length >= 6 ? 6 : out.length >= 4 ? 4 : out.length === 3 ? 2 : out.length;
  return out.slice(0, keep);
}

export type BoxItem = { title: string; meta: string; href: string; closed: boolean };
export type Box = { key: string; label: string; kind: Kind | null; cls: string; count: number; all: string; items: BoxItem[]; latest: string; d3: number; d2: number; dSpan: number; tSpan: number; hideM: boolean };
export const MAX_ROWS = 8, MIN_ROWS = 4, MAX_BOXES = 9, MOBILE_ROWS = 6, MOBILE_BOXES = 6;
/** Box headline: the generic wording first, but when it has to be cut the post name is kept ("Constable: Written exam admit card"). */
export function boxTitle(e: Exam): string {
  let s = stripDeva(displayTitle(e.title_en)) || displayTitle(e.title_en);
  for (let i = 0; i < 3; i++) s = s.replace(LEAD, '');
  s = s.charAt(0).toUpperCase() + s.slice(1);
  if (s.length <= 64) return s;
  const m = s.match(/^(.*?)\s+for\s+(?:the\s+)?posts?\s+of\s+([^,(:.;]+)/i);
  if (m && m[1].length >= 6) {
    // Keep the first parenthesised qualifier after the post name, e.g. "(Operator)", so sibling notices stay distinguishable.
    const q = s.slice(m[0].length).match(/^\s*(\([^)]{1,40}\))/);
    const qual = q ? ` ${q[1]}` : '';
    return clip(`${m[2].trim()}: ${m[1].trim()}`, 64 - qual.length) + qual;
  }
  return clip(s, 64);
}
const clipTitle = boxTitle;
const toItem = (e: Exam): BoxItem => ({ title: clipTitle(e), meta: metaLine(e), href: href(`/exams/${e.id}/`), closed: isClosed(e) });
type Draft = { key: string; label: string; kind: Kind | null; cls: string; all: string; list: BoxItem[]; latest: string; total: number };
/** Section boxes, packed so every grid row has equal boxes with equal rows and no empty cell. Sections with fewer than MIN_ROWS items are dropped. */
export function sectionBoxes(): Box[] {
  const rows = latestRows().map((r) => r.e).filter((e) => !isHindi(e.title_en));
  const kindOfRow = (e: Exam) => displayKind(e);
  const byKind = (k: Kind) => rows.filter((e) => { const d = kindOfRow(e); return d.kind === k && !(k === 'job' && !isRecruit(e)); });
  const drafts: Draft[] = [];
  const add = (key: string, label: string, kind: Kind | null, cls: string, all: string, list: Exam[]) => {
    // Skip notices whose visible title equals one already listed in this box.
    const seen = new Set<string>();
    const items = list.filter((e) => !isClosed(e)).filter((e) => { const k = clipTitle(e).toLowerCase(); if (seen.has(k)) return false; seen.add(k); return true; });
    if (items.length >= MIN_ROWS) drafts.push({ key, label, kind, cls, all, list: items.slice(0, MAX_ROWS * 2).map(toItem), latest: items[0].first_published, total: items.length });
  };
  const jobs = byKind('job');
  add('jobs', 'Latest jobs', 'job', KINDS.job.cls, '/jobs/', jobs);
  add('results', 'Results', 'result', KINDS.result.cls, '/results/', byKind('result'));
  add('admit', 'Admit cards', 'admit-card', KINDS['admit-card'].cls, '/admit-cards/', byKind('admit-card'));
  add('keys', 'Answer keys', 'answer-key', KINDS['answer-key'].cls, '/answer-keys/', byKind('answer-key'));
  add('admission', 'Admissions', 'admission', KINDS.admission.cls, '/admissions/', byKind('admission'));
  add('syllabus', 'Syllabus', 'syllabus', KINDS.syllabus.cls, '/syllabus/', byKind('syllabus'));
  add('scholarship', 'Scholarships', 'scholarship', KINDS.scholarship.cls, '/scholarships/', byKind('scholarship'));
  add('yojana', 'Yojana', 'yojana', KINDS.yojana.cls, '/yojana/', byKind('yojana'));
  // Department boxes use jobs that the Latest jobs box does not already show.
  const shown = new Set(jobs.slice(0, MAX_ROWS).map((e) => e.id));
  for (const d of DEPTS) add(`dept-${d.key}`, `${d.label} jobs`, 'job', KINDS.job.cls, `/find/?dept=${d.key}`, jobs.filter((e) => e.dept === d.key && !shown.has(e.id)));
  if (guides.length >= MIN_ROWS) drafts.push({ key: 'documents', label: 'Documents', kind: null, cls: 'k-other', all: '/documents/', list: guides.slice(0, MAX_ROWS).map((g) => ({ title: clip(g.title_en, 64), meta: `Guide \u00b7 ${shortDate(g.last_verified)}`, href: href(`/guides/${g.id}/`), closed: false })), latest: g0(guides.map((g) => g.last_verified)), total: guides.length });
  drafts.sort((a, b) => Math.min(b.list.length, MAX_ROWS) - Math.min(a.list.length, MAX_ROWS) || b.latest.localeCompare(a.latest));
  const picked = drafts.slice(0, MAX_BOXES);
  const n = picked.length;
  const group = (i: number, size: number) => picked.slice(Math.floor(i / size) * size, Math.floor(i / size) * size + size);
  const cap = (i: number, size: number) => Math.min(MAX_ROWS, ...group(i, size).map((d) => d.list.length));
  const rem3 = n % 3;
  return picked.map((d, i) => ({
    key: d.key, label: d.label, kind: d.kind, cls: d.cls, count: d.total, all: d.all, latest: d.latest,
    items: d.list.slice(0, MAX_ROWS),
    d3: cap(i, 3), d2: cap(i, 2),
    // Wide spans in a short last row: no empty cell at any width.
    dSpan: rem3 && i >= n - rem3 ? 6 / rem3 : 2, tSpan: n % 2 && i === n - 1 ? 6 : 3,
    hideM: i >= MOBILE_BOXES,
  }));
}
function g0(a: string[]): string { return a.reduce((m, x) => (x > m ? x : m), ''); }
