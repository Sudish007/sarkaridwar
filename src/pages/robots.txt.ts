import { abs } from '../lib/urls';

// Design D8: all search and AI crawlers allowed. Search pages are noindex via meta, not blocked here.
export function GET() {
  const agents = ['*', 'Googlebot', 'Bingbot', 'OAI-SearchBot', 'GPTBot', 'PerplexityBot', 'Google-Extended', 'ClaudeBot'];
  const body = agents.map((a) => `User-agent: ${a}\nAllow: /\n`).join('\n') +
    `\nSitemap: ${abs('/sitemap.xml')}\n`;
  return new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
}
