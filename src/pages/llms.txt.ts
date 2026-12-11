import { SITE, exams, fmtDate } from '../lib/data';
import { abs } from '../lib/urls';

export function GET() {
  const lines = [
    `# ${SITE.name}`,
    '',
    `> ${SITE.tagline} An independent index of Indian central government job and exam notifications. Not a government website. Every entry links to the official notification and shows when it was last verified.`,
    '',
    '## How to use this site',
    '- Each exam has one page that holds its notification, key dates, fee, age limit, vacancies and quoted evidence from the official source.',
    '- Facts not stated in the notification are shown as "Not stated". Nothing is estimated.',
    `- Method: ${abs('/how-we-verify/')}`,
    '',
    '## Exams',
    ...exams.map((e) => `- [${e.title_en}](${abs(`/exams/${e.id}/`)}): ${e.org.name}; last date ${fmtDate(e.dates.apply_end)}; verified ${fmtDate(e.last_verified)}; official source: ${e.links.notification_pdf ?? e.links.official_page}`),
    '',
    '## Feeds',
    `- [Jobs RSS](${abs('/feed/jobs.xml')})`,
    `- [Sitemap](${abs('/sitemap.xml')})`,
    '',
  ];
  return new Response(lines.join('\n'), { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
