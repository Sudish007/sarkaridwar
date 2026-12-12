// Facets (qualification, department, state), homepage boxes, hot picks and badges. All derived from data/exams and data/guides.
import { exams, guides, kindOf, isOpen, isRecruit, shortTitle, daysUntil, buildDate, DAY, closingSoon, openFirst, dedupe, isHindi, type Exam, type Kind } from './data';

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

// ---- homepage boxes ----
export type BoxItem = { title: string; path: string; org: string; badge: BadgeInfo | null };
export type BoxDef = { id: string; label: string; cat: string; more: string; items: BoxItem[] };
const asItem = (e: Exam): BoxItem => ({ title: shortTitle(e.title_en), path: `/exams/${e.id}/`, org: e.org.short, badge: badge(e) });
const ofKind = (k: Kind) => dedupe(exams.filter((e) => kindOf(e) === k && !isHindi(e.title_en)));
const moreFor = (slug: string, find: string) => landingPath(slug) ?? `/find/?${find}`;

export const MIN_BOX = 3;
export function boxes(n = 15): BoxDef[] {
  const J = dedupe(openFirst(jobs.filter((e) => !isHindi(e.title_en))));
  const defs: { id: string; label: string; cat: string; more: string; list: Exam[] }[] = [
    { id: 'jobs', label: 'Latest Jobs', cat: 'jobs', more: '/jobs/', list: J },
    { id: 'results', label: 'Results', cat: 'results', more: '/results/', list: ofKind('result') },
    { id: 'admit', label: 'Admit Cards', cat: 'admit', more: '/admit-cards/', list: ofKind('admit-card') },
    { id: 'keys', label: 'Answer Keys', cat: 'key', more: '/answer-keys/', list: ofKind('answer-key') },
    { id: 'admission', label: 'Admissions', cat: 'admission', more: '/admissions/', list: ofKind('admission') },
    { id: 'syllabus', label: 'Syllabus', cat: 'syllabus', more: '/syllabus/', list: ofKind('syllabus') },
    { id: 'scholarship', label: 'Scholarships', cat: 'scholarship', more: '/scholarships/', list: ofKind('scholarship') },
    { id: 'yojana', label: 'Yojana', cat: 'yojana', more: '/yojana/', list: ofKind('yojana') },
    { id: '10th', label: '10th Pass Jobs', cat: 'indigo', more: moreFor('10th-pass', 'qual=10th'), list: J.filter(FACETS.find((f) => f.slug === '10th-pass')!.test) },
    { id: '12th', label: '12th Pass Jobs', cat: 'olive', more: moreFor('12th-pass', 'qual=12th'), list: J.filter(FACETS.find((f) => f.slug === '12th-pass')!.test) },
    { id: 'graduate', label: 'Graduate Jobs', cat: 'key', more: moreFor('graduate', 'qual=graduate'), list: J.filter(FACETS.find((f) => f.slug === 'graduate')!.test) },
    { id: 'iti', label: 'ITI and Diploma Jobs', cat: 'syllabus', more: '/find/?qual=iti', list: J.filter((e) => qualsOf(e).some((q) => q === 'iti' || q === 'diploma')) },
    { id: 'railway', label: 'Railway Jobs', cat: 'yojana', more: moreFor('railway', 'dept=railway'), list: J.filter((e) => e.dept === 'railway') },
    { id: 'bank', label: 'Bank Jobs', cat: 'results', more: moreFor('bank', 'dept=bank'), list: J.filter((e) => e.dept === 'bank') },
    { id: 'police', label: 'Police and Defence Jobs', cat: 'admit', more: moreFor('police', 'dept=police'), list: J.filter((e) => e.dept === 'police' || e.dept === 'defence') },
    { id: 'teaching', label: 'Teaching Jobs', cat: 'admission', more: moreFor('teaching', 'dept=teaching'), list: J.filter((e) => e.dept === 'teaching') },
    { id: 'ssc', label: 'SSC Jobs', cat: 'key', more: moreFor('ssc', 'dept=ssc'), list: J.filter((e) => e.dept === 'ssc') },
    { id: 'state-psc', label: 'State PSC Jobs', cat: 'scholarship', more: moreFor('state-psc', 'dept=state-psc'), list: J.filter((e) => e.dept === 'state-psc') },
    { id: 'psu', label: 'PSU and Research Jobs', cat: 'olive', more: moreFor('psu', 'dept=psu'), list: J.filter((e) => e.dept === 'psu') },
    { id: 'state', label: 'State-wise Jobs', cat: 'docs', more: '/find/', list: J.filter((e) => !!e.state) },
    // One box per state that has enough jobs, most jobs first.
    ...STATES.map((s) => ({ s, list: J.filter((e) => e.state === s.name) })).filter((x) => x.list.length >= MIN_BOX).sort((a, b) => b.list.length - a.list.length).slice(0, 4)
      .map((x, i) => ({ id: `st-${x.s.slug}`, label: `${x.s.name} Jobs`, cat: ['jobs', 'results', 'admit', 'yojana'][i % 4], more: moreFor(x.s.slug, `state=${x.s.slug}`), list: x.list })),
  ];
  // A notice may appear in its kind box and in a facet box (like the reference's category and qualification boxes).
  const out: BoxDef[] = defs.map((d) => {
    const picked = d.list.slice(0, n);
    return { id: d.id, label: d.label, cat: d.cat, more: d.more, items: picked.map(asItem) };
  });
  if (guides.length) out.push({ id: 'documents', label: 'Documents and Certificates', cat: 'docs', more: '/documents/', items: guides.slice(0, n).map((g) => ({ title: g.title_en, path: `/guides/${g.id}/`, org: 'Guide', badge: null })) });
  // A box with fewer than MIN_BOX items would leave an empty column, so it stays hidden until the pipeline fills it.
  const KEEP_EMPTY = new Set(['admission', 'syllabus', 'scholarship', 'yojana']);
  return out.filter((b) => b.items.length >= MIN_BOX || KEEP_EMPTY.has(b.id));
}

// ---- hot picks for the tile grid ----
export type Pick = { e: Exam; cat: string };
const TILE_CATS = ['jobs', 'results', 'admit', 'yojana', 'syllabus', 'admission', 'scholarship', 'indigo'];
/** Newest open jobs, jobs closing within 7 days and jobs with most posts, interleaved and de-duplicated. Fills with the newest other notices. */
export function hotPicks(n = 8): Pick[] {
  const open = jobs.filter((e) => isOpen(e) && !isHindi(e.title_en));
  const lists = [
    open,
    closingSoon(50).filter((e) => daysUntil(e.dates.apply_end!) <= 7),
    [...open].sort((a, b) => (b.total_vacancies ?? 0) - (a.total_vacancies ?? 0)).filter((e) => (e.total_vacancies ?? 0) > 0),
  ];
  const seen = new Set<string>(), picked: Exam[] = [];
  for (let i = 0; picked.length < n && i < 60; i++) {
    for (const l of lists) { const e = l[Math.floor(i / 1)] ; if (e && !seen.has(e.id) && picked.length < n) { seen.add(e.id); picked.push(e); } }
    if (lists.every((l) => i >= l.length)) break;
  }
  const rest = openFirst([...jobs, ...exams].filter((e) => !seen.has(e.id) && kindOf(e) !== 'syllabus' && !isHindi(e.title_en) && (e.total_vacancies != null || !!e.dates.apply_end)));
  for (const e of rest) { if (picked.length >= n) break; if (!seen.has(e.id)) { seen.add(e.id); picked.push(e); } }
  return picked.map((e, i) => ({ e, cat: TILE_CATS[i % TILE_CATS.length] }));
}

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