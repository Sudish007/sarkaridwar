import { findable, qualsOf, stateSlug } from '../lib/facets';
import { kindOf, buildDate, shortTitle } from '../lib/data';

// Compact index for /find/. Row: [id, title, orgShort, stateSlug, dept, qualKeys, kind, applyEnd, vacancies, firstPublished(YYYY-MM-DD)]
export const GET = () => {
  const items = findable.map((e) => [e.id, shortTitle(e.title_en), e.org.short, stateSlug(e), e.dept ?? '', qualsOf(e), kindOf(e), e.dates.apply_end ?? '', e.total_vacancies ?? 0, e.first_published.slice(0, 10)]);
  return new Response(JSON.stringify({ generated: buildDate.toISOString().slice(0, 10), items }), { headers: { 'Content-Type': 'application/json; charset=utf-8' } });
};
