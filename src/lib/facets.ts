// Facets (qualification, department, state), feed view-model and badges. All derived from data/exams and data/guides.
import { exams, byType, kindOf, isClosed, isRecruit, daysUntil, buildDate, istDay, DAY, TYPES, closingSoon, isHindi, type Exam } from './data';
import { titleKey } from './title';

export const slugify = (s: string) => s.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

export type Qual = { key: string; slug: string; label: string; tags: string[] };
export const QUALS: Qual[] = [
  { key: '8th', slug: '8th-pass', label: '8th pass', tags: ['8th'] },
  { key: '10th', slug: '10th-pass', label: '10th pass', tags: ['10th'] },
  { key: '12th', slug: '12th-pass', label: '12th pass', tags: ['12th'] },
  { key: 'iti', slug: 'iti', label: 'ITI', tags: ['iti'] },
  { key: 'diploma', slug: 'diploma', label: 'Diploma', tags: ['diploma'] },
  { key: 'graduate', slug: 'graduate', label: 'Graduate', tags: ['graduate'] },
  { key: 'pg', slug: 'post-graduate', label: 'Post graduate', tags: ['pg'] },
  { key: 'engineering', slug: 'engineering', label: 'Engineering', tags: ['engineering', 'btech'] },
  { key: 'medical', slug: 'medical', label: 'Medical and nursing', tags: ['medical'] },
];
export type Dept = { key: string; label: string };
export const DEPTS: Dept[] = [
  { key: 'railway', label: 'Railway' }, { key: 'bank', label: 'Bank' }, { key: 'ssc', label: 'SSC' }, { key: 'upsc', label: 'UPSC' },
  { key: 'police', label: 'Police' }, { key: 'defence', label: 'Defence' }, { key: 'teaching', label: 'Teaching' },
  { key: 'psu', label: 'PSU' }, { key: 'state-psc', label: 'State PSC' },
];
export const qualsOf = (e: Exam): string[] => QUALS.filter((q) => q.tags.some((t) => e.qualification_tags.includes(t))).map((q) => q.key);
export const stateSlug = (e: Exam) => (e.state ? slugify(e.state) : '');

export const jobs = exams.filter(isRecruit);
export const findable = exams.filter((e) => isRecruit(e) || kindOf(e) === 'admission');
/** States present in the data, sorted by name. */
export const STATES = [...new Set(findable.map((e) => e.state).filter((s): s is string => !!s))].sort().map((name) => ({ name, slug: slugify(name) }));

export type Facet = { slug: string; label: string; title: string; test: (e: Exam) => boolean; find: string };
export const FACETS: Facet[] = [
  ...QUALS.map((q) => ({ slug: q.slug, label: q.label, title: `${q.label} government jobs`, test: (e: Exam) => qualsOf(e).includes(q.key), find: `qual=${q.key}` })),
  ...DEPTS.map((d) => ({ slug: d.key, label: d.label, title: `${d.label} jobs`, test: (e: Exam) => e.dept === d.key, find: `dept=${d.key}` })),
  ...STATES.map((s) => ({ slug: s.slug, label: s.name, title: `${s.name} government jobs`, test: (e: Exam) => e.state === s.name, find: `state=${s.slug}` })),
];
/** Landing pages exist only when at least 3 job records match (no thin pages). */
export const landings = FACETS.map((f) => ({ ...f, list: jobs.filter(f.test) })).filter((f) => f.list.length >= 3 && !/^\d+$/.test(f.slug));
export const landingPath = (slug: string) => (landings.some((l) => l.slug === slug) ? `/jobs/${slug}/` : null);

// ---- badges ----
export type BadgeInfo = { cls: 'new' | 'soon' | 'today' | 'closed'; text: string };
export function badge(e: Exam): BadgeInfo | null {
  const k = kindOf(e), end = e.dates.apply_end;
  if (end && (k === 'job' || k === 'admission')) {
    const n = daysUntil(end);
    if (n < 0) return { cls: 'closed', text: 'Closed' };
    if (n === 0) return { cls: 'today', text: 'Last date today' };
    if (n <= 7) return { cls: 'soon', text: `Closing in ${n} day${n === 1 ? '' : 's'}` };
  }
  if (buildDate.getTime() - new Date(e.first_published).getTime() < 3 * DAY) return { cls: 'new', text: 'New' };
  return null;
}

const moreFor = (slug: string, find: string) => landingPath(slug) ?? `/find/?${find}`;
// ---- browse chips (always shown, link to landing pages or the filter page with a count) ----
export type Chip = { label: string; path: string; count: number };
export function browseChips(): Chip[] {
  const f = findable;
  const q = QUALS.map((x) => ({ label: x.label, path: moreFor(x.slug, `qual=`), count: f.filter((e) => qualsOf(e).includes(x.key)).length }));
  const d = DEPTS.map((x) => ({ label: x.label, path: moreFor(x.key, `dept=`), count: f.filter((e) => e.dept === x.key).length }));
  const k = ([['Admissions', '/admissions/', 'admission'], ['Syllabus', '/syllabus/', 'syllabus'], ['Scholarships', '/scholarships/', 'scholarship'], ['Yojana', '/yojana/', 'yojana']] as const)
    .map(([label, path, kind]) => ({ label, path, count: exams.filter((e) => kindOf(e) === kind).length }));
  return [...q, ...d, ...k];
}
// ---- feed view-model (home page and hubs) ----
/** A home-page section with fewer items than this is hidden. */
export const MIN_SECTION = 3;

export type StatusInfo = { cls: 'new' | 'soon' | 'today' | 'closed' | 'open' | 'none'; text: string };
export function status(e: Exam): StatusInfo {
  const b = badge(e);
  if (b) return b;
  const k = kindOf(e), end = e.dates.apply_end;
  if (end && (k === 'job' || k === 'admission') && daysUntil(end) > 7) return { cls: 'open', text: 'Open' };
  return { cls: 'none', text: '' };
}

export type FeedRow = { e: Exam; updates: number; others: Exam[]; updatesText: string };
/** Newest first; near-duplicates (same organisation, kind and normalised title) collapse into the newest record. */
export function feedRows(list: Exam[]): FeedRow[] {
  const sorted = [...list].sort((a, b) => b.first_published.localeCompare(a.first_published) || a.id.localeCompare(b.id));
  const rows = new Map<string, FeedRow>();
  for (const e of sorted) {
    const key = [e.org.short.toLowerCase(), kindOf(e), titleKey(e.title_en, e.org.short)].join('|');
    const row = rows.get(key);
    if (row) { row.others.push(e); row.updates++; row.updatesText = `${row.updates} updates`; }
    else rows.set(key, { e, updates: 1, others: [], updatesText: '' });
  }
  return [...rows.values()];
}

export type DayGroup = { key: 'today' | 'yesterday' | 'week' | 'earlier'; label: string; rows: FeedRow[] };
/** Groups rows (already newest first) by IST calendar day: Today, Yesterday, This week (previous 2 to 6 days), Earlier. Empty groups are dropped. */
export function groupByDay(rows: FeedRow[]): DayGroup[] {
  const today = istDay(buildDate);
  const groups: DayGroup[] = [
    { key: 'today', label: 'Today', rows: [] }, { key: 'yesterday', label: 'Yesterday', rows: [] },
    { key: 'week', label: 'This week', rows: [] }, { key: 'earlier', label: 'Earlier', rows: [] },
  ];
  for (const r of rows) {
    const n = Math.round((today - istDay(new Date(r.e.first_published))) / DAY);
    groups[n <= 0 ? 0 : n === 1 ? 1 : n < 7 ? 2 : 3].rows.push(r);
  }
  return groups.filter((g) => g.rows.length);
}

export const latestRows = (): FeedRow[] => feedRows(exams.filter((e) => !isClosed(e) && !isHindi(e.title_en)));
export const archiveRows = (): FeedRow[] => feedRows(exams.filter(isClosed));

export type Tab = { key: string; label: string; count: number; path: string };
/** All plus only the types that have at least one current row. */
export function tabs(): Tab[] {
  const rows = latestRows();
  const out: Tab[] = [{ key: 'all', label: 'All', count: rows.length, path: '/' }];
  for (const t of TYPES) {
    const count = rows.filter((r) => kindOf(r.e) === t.kind).length;
    if (count >= 1) out.push({ key: t.slug, label: t.label, count, path: `/${t.slug}/` });
  }
  return out;
}

/** Open jobs and admissions that close soonest. Empty when none qualify. */
export const closingSoonStrip = (n = 3): Exam[] => closingSoon(200).filter((e) => !isHindi(e.title_en)).slice(0, n);
/** Newest current notices, one per near-duplicate group. Empty when none qualify. */
export const latestStrip = (n = 4): Exam[] => latestRows().slice(0, n).map((r) => r.e);
/** Browse chips with at least one record. Paths already point to a landing page where one exists. */
export const railChips = (): Chip[] => browseChips().filter((c) => c.count >= 1);

/** Records a hub lists: its kind, newest first, without closed jobs and admissions (those live on /archive/). */
export const hubItems = (slug: string): Exam[] => byType(slug).filter((e) => !isClosed(e));
export type MonthGroup = { key: string; label: string; rows: FeedRow[] };
const MONTH_NAMES = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
/** Groups rows (newest first) by the month they were first published. */
export function groupByMonth(rows: FeedRow[]): MonthGroup[] {
  const out: MonthGroup[] = [];
  for (const r of rows) {
    const key = r.e.first_published.slice(0, 7);
    let g = out[out.length - 1];
    if (!g || g.key !== key) { g = { key, label: `${MONTH_NAMES[+key.slice(5, 7) - 1]} ${key.slice(0, 4)}`, rows: [] }; out.push(g); }
    g.rows.push(r);
  }
  return out;
}