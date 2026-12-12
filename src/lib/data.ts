import site from '../../config/site.json';

export interface Evidence { quote: string; page?: number | null; source_url: string }
export type Kind = 'job' | 'result' | 'admit-card' | 'answer-key' | 'syllabus' | 'admission' | 'scholarship' | 'yojana';
export interface Exam {
  id: string;
  kind?: Kind;
  /** Full state or UT name when the notice is state-specific. */
  state?: string | null;
  /** Department group: railway, bank, ssc, upsc, police, defence, teaching, psu, state-psc, health, postal, university, board, other. */
  dept?: string | null;
  summary_en?: string | null;
  last_updated?: string | null;
  confidence?: number | null;
  org: { name: string; short: string; official_site: string };
  title_en: string;
  title_hi?: string | null;
  notice_no?: string | null;
  level: string;
  qualification_tags: string[];
  total_vacancies?: number | null;
  posts: { name: string; vacancies?: number | null; eligibility?: string | null; pay_level?: string | null; age_note?: string | null }[];
  dates: Record<string, string | null | undefined>;
  fee: { category: string; amount_inr: number }[];
  age: { min?: number | null; max?: number | null; as_on?: string | null; dob_from?: string | null; dob_to?: string | null; relaxation_note?: string | null };
  selection_stages: string[];
  links: { notification_pdf?: string | null; notification_pdf_hi?: string | null; apply?: string | null; official_page?: string | null; official_site: string };
  evidence: Record<string, Evidence>;
  status: string;
  first_published: string;
  last_verified: string;
  corrections: { date: string; note: string }[];
  fee_note?: string | null;
  caveats: string[];
  partial: boolean;
  editorial_notes: string[];
  review: { reviewer: string; status: string; reviewed_at?: string | null; extractor: string; source_sha256: string };
}

const T = (site.targets as Record<string, { origin: string; base: string; noindex: boolean }>)[site.target];
if (!T) throw new Error('config/site.json: unknown target ' + site.target);
/** origin: scheme+host. base: '' or '/path' without trailing slash. url: origin+base, no trailing slash. */
export const SITE = { ...site, origin: T.origin, base: T.base, url: T.origin + T.base, noindex: T.noindex };
/** Site-relative link that includes the deploy base. p must start with '/'. */
export const href = (p: string) => SITE.base + p;
/** Absolute URL for the current target. p must start with '/'. */
export const abs = (p: string) => SITE.url + p;
export const TYPES = [
  { slug: 'jobs', kind: 'job', label: 'Jobs', blurb: 'Recruitment and entry-exam notifications from central bodies, each linked to the official notice.' },
  { slug: 'admit-cards', kind: 'admit-card', label: 'Admit Cards', blurb: 'Admit card releases, linked to the official download page.' },
  { slug: 'results', kind: 'result', label: 'Results', blurb: 'Result announcements, linked to the official result notice.' },
  { slug: 'answer-keys', kind: 'answer-key', label: 'Answer Keys', blurb: 'Provisional and final answer keys, linked to the official notice.' },
  { slug: 'syllabus', kind: 'syllabus', label: 'Syllabus', blurb: 'Exam syllabus and scheme documents, linked to the official source.' },
  { slug: 'admissions', kind: 'admission', label: 'Admissions', blurb: 'Admission notifications, linked to the official source.' },
  { slug: 'scholarships', kind: 'scholarship', label: 'Scholarships', blurb: 'Scholarship and fellowship notices, linked to the official portal.' },
  { slug: 'yojana', kind: 'yojana', label: 'Yojana', blurb: 'Government scheme (yojana) notices, linked to the official source.' },
] as const;
export type TypeEntry = (typeof TYPES)[number];
export const KIND_BY_SLUG: Record<string, Kind> = Object.fromEntries(TYPES.map((t) => [t.slug, t.kind]));
export const HUB_BY_KIND = Object.fromEntries(TYPES.map((t) => [t.kind, t])) as Record<Kind, TypeEntry>;
/** Records written before the kind field existed are jobs. */
export const kindOf = (e: Exam): Kind => e.kind ?? 'job';
export const hubOf = (e: Exam): TypeEntry => HUB_BY_KIND[kindOf(e)];

const raw = import.meta.glob('../../data/exams/*.json', { eager: true, import: 'default' }) as Record<string, Exam>;

function check(e: Exam, file: string) {
  const need = ['id', 'title_en', 'org', 'links', 'last_verified', 'first_published', 'review'] as const;
  for (const k of need) if (!(e as any)[k]) throw new Error(`${file}: missing ${k}`);
  if (!e.links.official_site || !(e.links.notification_pdf || e.links.official_page)) throw new Error(`${file}: official link missing`);
  if (!/^[a-z0-9-]+$/.test(e.id)) throw new Error(`${file}: bad id`);
  if (e.kind && !TYPES.some((t) => t.kind === e.kind)) throw new Error(`${file}: bad kind ${e.kind}`);
}

/** Build date. BUILD_DATE=YYYY-MM-DD overrides for reproducible builds. */
export const buildDate: Date = process.env.BUILD_DATE ? new Date(process.env.BUILD_DATE + 'T00:00:00+05:30') : new Date();

export const DAY = 86400000;
/** Calendar day in India (IST) as a UTC-midnight timestamp, for day differences. */
function istDay(d: Date): number {
  const ist = new Date(d.getTime() + 5.5 * 3600000);
  return Date.UTC(ist.getUTCFullYear(), ist.getUTCMonth(), ist.getUTCDate());
}
export function daysUntil(iso: string): number {
  const [y, m, d] = iso.split('-').map(Number);
  return Math.round((Date.UTC(y, m - 1, d) - istDay(buildDate)) / DAY);
}

export type Chip = { kind: 'open' | 'soon' | 'closed' | 'released' | 'unknown'; text: string };
export function statusChip(e: Exam): Chip {
  const end = e.dates.apply_end;
  // An apply window only means something for jobs and admissions.
  if (end && (kindOf(e) === 'job' || kindOf(e) === 'admission')) {
    const n = daysUntil(end);
    if (n < 0) return { kind: 'closed', text: 'Closed' };
    if (n === 0) return { kind: 'soon', text: 'Closes today' };
    if (n <= 7) return { kind: 'soon', text: `Closes in ${n} day${n === 1 ? '' : 's'}` };
    return { kind: 'open', text: 'Open' };
  }
  if (e.dates.notification) return { kind: 'released', text: 'Released' };
  return { kind: 'unknown', text: 'Details pending' };
}
export const isOpen = (e: Exam) => !!e.dates.apply_end && daysUntil(e.dates.apply_end) >= 0 && (kindOf(e) === 'job' || kindOf(e) === 'admission');

export const exams: Exam[] = Object.entries(raw)
  .map(([f, e]) => { check(e, f); return e; })
  .sort((a, b) => b.first_published.localeCompare(a.first_published) || a.id.localeCompare(b.id));

/** Short display title: drops "Important Notice:" style lead-ins, "Home / Careers" crumbs and trailing portal text, then caps the length at a word boundary. */
export function shortTitle(title: string, max = 90): string {
  let s = title.replace(/\s+/g, ' ').trim()
    .replace(/\s*Home \/ Careers\.?$/i, '')
    .replace(/\s*\((?:The online application portal|Online application portal)[\s\S]*$/i, '')
    .replace(/^(?:important\s+notice|public\s+notice|press\s+release|notice)\s*[:\-\u2013]\s*/i, '')
    .replace(/^(?:advertisement|advt\.?)\s*(?:no\.?)?\s*[A-Za-z0-9][\w\/().\-]*\s*[-\u2013:]\s+(?=\S)/i, '')
    .replace(/^regarding\s+/i, '');
  s = s.charAt(0).toUpperCase() + s.slice(1);
  if (s.length <= max) return s;
  const cut = s.slice(0, max - 1);
  return cut.slice(0, Math.max(cut.lastIndexOf(' '), 40)).replace(/[\s,;:(\-\u2013&]+$/, '') + '\u2026';
}
const NOT_RECRUIT = /press release|correction|important notice|information (?:for|regarding)|e-?mail|\u0938\u0902\u0935\u093e\u0926|\u0938\u0942\u091a\u0940|\u0905\u092d\u094d\u092f\u0930\u094d\u0925\u0928|re-?schedul|corrigendum|addendum|extension of|schedule of|tentative schedule|scribe|self-slot|slot selection|city of exam|physical (?:efficiency|standard|screening)|driving efficiency|document verification|invalid application|absentee|notice to the candidates|written examination|e-?admit|\bPST\b|\bPET\b|\bDET\b|answer key|\u0909\u0924\u094d\u0924\u0930|\u0924\u093f\u0925\u093f|\u0914\u092a\u092c\u0902\u0927\u093f\u0915|\u0938\u0902\u0936\u094b\u0927\u0928|\u092a\u0930\u093f\u0923\u093e\u092e/i;
const IS_RECRUIT = /recruitment|vacanc|advt|advertisement|apply|application|engagement|apprentice|selection of|walk-?in|invit|posts? of|\bphase\b|selection posts|combined .*examination|examination,? 20\d\d|\u0935\u093f\u091c\u094d\u091e\u093e\u092a\u0928|\u0930\u093f\u0915\u094d\u0924/i;
/** A job record that announces a recruitment, as opposed to a schedule, extension, shortlist or candidate-level notice filed under jobs. */
export const isRecruit = (e: Exam): boolean => {
  if (kindOf(e) !== 'job') return false;
  if (NOT_RECRUIT.test(e.title_en) && !e.total_vacancies) return false;
  if (e.total_vacancies || e.dates.apply_end || e.dates.apply_start) return true;
  return IS_RECRUIT.test(e.title_en) && !NOT_RECRUIT.test(e.title_en);
};
export const examBySlug = (id: string) => exams.find((e) => e.id === id);
/** Records of the kind a hub slug stands for. Unknown slugs give an empty list. */
export const byType = (slug: string) => { const k = KIND_BY_SLUG[slug]; return k ? dedupe(exams.filter((e) => kindOf(e) === k)) : []; };
/** Keeps the first record for each short title and organisation (listings only; every record keeps its own page). */
export function dedupe(list: Exam[]): Exam[] {
  const seen = new Set<string>();
  return list.filter((e) => { const key = shortTitle(e.title_en, 200).toLowerCase() + '|' + e.org.short.toLowerCase(); if (seen.has(key)) return false; seen.add(key); return true; });
}
/** True when most letters are Devanagari (Hindi-only title). */
export const isHindi = (s: string): boolean => { const dev = (s.match(/[\u0900-\u097f]/g) ?? []).length; const lat = (s.match(/[A-Za-z]/g) ?? []).length; return dev > lat; };
/** Open and closing-soon first, undated next, closed last. Stable. */
export function openFirst(list: Exam[]): Exam[] {
  const rank = (e: Exam) => { const n = e.dates.apply_end && (kindOf(e) === 'job' || kindOf(e) === 'admission') ? daysUntil(e.dates.apply_end) : null; return n === null ? 1 : n < 0 ? 2 : 0; };
  return list.map((e, i) => ({ e, i })).sort((a, b) => rank(a.e) - rank(b.e) || a.i - b.i).map((x) => x.e);
}
/** Label for lists: a record filed as a job that is really a schedule, admit card or result notice shows what it is. */
export function displayKind(e: Exam): { kind: Kind; label: string } {
  const k = kindOf(e);
  if (k !== 'job' || isRecruit(e)) return { kind: k, label: '' };
  const t = e.title_en;
  if (/admit|e-?admit|city of exam|call letter/i.test(t)) return { kind: 'admit-card', label: '' };
  if (/answer key/i.test(t)) return { kind: 'answer-key', label: '' };
  if (/result|shortlist|merit list|\bPET\b|\bPST\b|\bDET\b|document verification/i.test(t)) return { kind: 'result', label: 'Update' };
  return { kind: 'job', label: 'Notice' };
}

export function closingSoon(limit = 5): Exam[] {
  return exams.filter(isOpen).sort((a, b) => a.dates.apply_end!.localeCompare(b.dates.apply_end!)).slice(0, limit);
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export function fmtDate(iso?: string | null): string {
  if (!iso) return 'Not stated';
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
}
export const isoDate = (iso: string) => iso.slice(0, 10);

export function collections(kind: 'org' | 'qualification', min = 3) {
  const map = new Map<string, Exam[]>();
  for (const e of exams) {
    const keys = kind === 'org' ? [e.org.short.toLowerCase()] : e.qualification_tags;
    for (const k of keys) map.set(k, [...(map.get(k) ?? []), e]);
  }
  return [...map.entries()].filter(([, v]) => v.length >= min).map(([key, list]) => ({ key, list }));
}

export interface Guide {
  id: string; title_en: string; summary_en: string; steps: string[]; documents_needed?: string[];
  fee_note?: string | null; official_links?: { label: string; url: string }[]; state_note?: string | null;
  faq?: { q: string; a: string }[]; last_verified: string;
}
const rawGuides = import.meta.glob('../../data/guides/*.json', { eager: true, import: 'default' }) as Record<string, Guide>;
export const guides: Guide[] = Object.entries(rawGuides)
  .map(([f, g]) => {
    for (const k of ['id', 'title_en', 'summary_en', 'steps', 'last_verified'] as const) if (!(g as any)[k]) throw new Error(`${f}: missing ${k}`);
    if (!/^[a-z0-9-]+$/.test(g.id)) throw new Error(`${f}: bad id`);
    return g;
  })
  .sort((a, b) => a.title_en.localeCompare(b.title_en));
export const guideBySlug = (id: string) => guides.find((g) => g.id === id);

/** A channel button renders only for a non-empty https URL set in config/site.json. */
export const channelUrl = (k: 'whatsapp' | 'telegram'): string | null => {
  const v = String((site as any).channels?.[k] ?? '').trim();
  return /^https:\/\//.test(v) ? v : null;
};

export const LATEST_VERIFIED = exams.reduce((m, e) => (e.last_verified > m ? e.last_verified : m), '');

