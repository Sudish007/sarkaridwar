import { SITE, TYPES, byType, fmtDate, type Exam } from '../lib/data';
import { abs } from '../lib/urls';

const entry = (e: Exam) => `- [${e.title_en}](${abs(`/exams/${e.id}/`)}): ${e.org.name}${e.dates.apply_end ? `; last date ${fmtDate(e.dates.apply_end)}` : ''}; verified ${fmtDate(e.last_verified)}${e.review.status === 'auto-published' ? '; auto-published, not yet editor reviewed' : ''}; official source: ${e.links.notification_pdf ?? e.links.official_page}`;
export function GET() {
  const kinds = TYPES.map((t) => ({ t, list: byType(t.slug) })).filter((k) => k.list.length > 0);
  const lines = [
    `# ${SITE.name}`,
    '',
    `> ${SITE.tagline} An independent index of Indian government jobs, results, admit cards, answer keys, syllabus documents and admissions. Not a government website. Every entry links to the official notification and shows when it was last verified.`,
    '',
    '## How to use this site',
    '- Each entry has one page that holds the official notice link, the key dates it states and quoted evidence from the official source. Job pages also show fee, age limit and vacancies.',
    '- Entries marked auto-published were added by software after automatic checks and are not yet editor reviewed.',
    '- Facts not stated in the notification are shown as "Not stated". Nothing is estimated.',
    `- Method: ${abs('/how-we-verify/')}`,
    '',
    ...kinds.flatMap(({ t, list }) => [`## ${t.label}`, `- [All ${t.label.toLowerCase()}](${abs(`/${t.slug}/`)})`, ...list.map(entry), '']),
    '## Feeds',
    ...kinds.map(({ t }) => `- [${t.label} RSS](${abs(`/feed/${t.slug}.xml`)})`),
    `- [Sitemap](${abs('/sitemap.xml')})`,
    '',
  ];
  return new Response(lines.join('\n'), { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
