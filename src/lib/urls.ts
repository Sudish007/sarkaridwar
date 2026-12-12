import { abs, TYPES, byType, collections, exams, buildDate, kindOf, guides } from './data';
import { landings, hubItems, archiveRows } from './facets';

export const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

export const STATIC_PAGES = ['/about/', '/how-we-verify/', '/corrections/', '/contact/', '/privacy/', '/disclaimer/'];

export function pageUrls(): { loc: string; lastmod?: string }[] {
  const latest = exams.reduce((m, e) => (e.last_verified > m ? e.last_verified : m), '');
  const out: { loc: string; lastmod?: string }[] = [{ loc: abs('/'), lastmod: latest || undefined }];
  for (const t of TYPES) {
    const list = hubItems(t.slug);
    if (list.length) out.push({ loc: abs(`/${t.slug}/`), lastmod: list.reduce((m, e) => (newest(e) > m ? newest(e) : m), '') });
  }
  out.push({ loc: abs('/find/') });
  if (archiveRows().length) out.push({ loc: abs('/archive/') });
  for (const l of landings) out.push({ loc: abs(`/jobs/${l.slug}/`) });
  for (const t of TYPES) {
    const last = Math.ceil(hubItems(t.slug).length / 30);
    for (let i = 2; i <= last; i++) out.push({ loc: abs(`/${t.slug}/${i}/`) });
  }
  if (guides.length) {
    out.push({ loc: abs('/documents/') });
    for (const g of guides) out.push({ loc: abs(`/guides/${g.id}/`), lastmod: g.last_verified });
  }
  for (const c of collections('org', 3)) out.push({ loc: abs(`/org/${c.key}/`) });
  for (const c of collections('qualification', 3)) out.push({ loc: abs(`/qualification/${c.key}/`) });
  for (const p of STATIC_PAGES) out.push({ loc: abs(p) });
  return out;
}

const newest = (e: { last_verified: string; last_updated?: string | null }) => (e.last_updated && e.last_updated > e.last_verified ? e.last_updated : e.last_verified);
export const examUrls = () => exams.map((e) => ({ loc: abs(`/exams/${e.id}/`), lastmod: newest(e) }));

/** Google News sitemaps only list articles published in the last two days. */
export function newsUrls() {
  const cutoff = buildDate.getTime() - 2 * 86400000;
  // Syllabus documents are reference pages, not news.
  return exams.filter((e) => kindOf(e) !== 'syllabus' && new Date(e.first_published).getTime() >= cutoff).map((e) => ({ loc: abs(`/exams/${e.id}/`), date: e.first_published, title: e.title_en }));
}

export const urlset = (items: { loc: string; lastmod?: string }[]) =>
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
  items.map((i) => `  <url><loc>${esc(i.loc)}</loc>${i.lastmod ? `<lastmod>${i.lastmod}</lastmod>` : ''}</url>`).join('\n') + `\n</urlset>\n`;

export const xml = (body: string, type = 'application/xml') => new Response(body, { headers: { 'Content-Type': `${type}; charset=utf-8` } });

export { abs };
