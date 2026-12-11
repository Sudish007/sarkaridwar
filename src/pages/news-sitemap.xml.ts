import { SITE } from '../lib/data';
import { newsUrls, esc, xml } from '../lib/urls';

export function GET() {
  const items = newsUrls();
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n` +
    items.map((i) => `  <url><loc>${esc(i.loc)}</loc><news:news><news:publication><news:name>${esc(SITE.name)}</news:name><news:language>en</news:language></news:publication><news:publication_date>${i.date}</news:publication_date><news:title>${esc(i.title)}</news:title></news:news></url>`).join('\n') +
    `\n</urlset>\n`;
  return xml(body);
}
