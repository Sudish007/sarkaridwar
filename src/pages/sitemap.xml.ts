import { abs, xml, newsUrls } from '../lib/urls';
import { exams } from '../lib/data';

export function GET() {
  const latest = exams.reduce((m, e) => (e.last_verified > m ? e.last_verified : m), '');
  const lm = latest ? `<lastmod>${latest}</lastmod>` : '';
  const maps = ['/sitemap-pages.xml', '/sitemap-exams.xml'];
  return xml(`<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
    maps.map((m) => `  <sitemap><loc>${abs(m)}</loc>${lm}</sitemap>`).join('\n') +
    (newsUrls().length ? `\n  <sitemap><loc>${abs('/news-sitemap.xml')}</loc>${lm}</sitemap>` : '') + `\n</sitemapindex>\n`);
}
