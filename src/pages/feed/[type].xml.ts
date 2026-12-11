import { SITE, TYPES, byType } from '../../lib/data';
import { abs, esc, xml } from '../../lib/urls';
import { answerBlock } from '../../lib/answer';

export function getStaticPaths() {
  return TYPES.map((t) => ({ params: { type: t.slug }, props: { label: t.label } }));
}

export function GET({ params, props }: { params: { type: string }; props: { label: string } }) {
  const items = byType(params.type);
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>${esc(SITE.name)}: ${esc(props.label)}</title><link>${abs(`/${params.type}/`)}</link><description>${esc(SITE.tagline)}</description><language>en-IN</language>\n` +
    items.map((e) => `<item><title>${esc(e.title_en)}</title><link>${abs(`/exams/${e.id}/`)}</link><guid>${abs(`/exams/${e.id}/`)}</guid><pubDate>${new Date(e.first_published).toUTCString()}</pubDate><description>${esc(answerBlock(e))}</description></item>`).join('\n') +
    `\n</channel></rss>\n`;
  return xml(body, 'application/rss+xml');
}
