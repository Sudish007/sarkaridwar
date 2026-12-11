// Offline JSON-LD validation: structure per schema.org / Google required properties, plus a
// check that markup values match what the page shows. This is NOT Google's Rich Results Test
// (that needs a public URL); it checks the same required fields locally.
import { mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const DIST = process.env.JSONLD_DIST || 'dist';
const SITE_CFG = JSON.parse(readFileSync('config/site.json', 'utf8'));
const TGT = SITE_CFG.targets[SITE_CFG.target];
const ORIGIN = TGT.origin + TGT.base;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const errors = [];
const stats = { pages: 0, blocks: 0, byType: {} };

function walk(d) {
  return readdirSync(d).flatMap((n) => {
    const p = join(d, n);
    return statSync(p).isDirectory() ? walk(p) : p.endsWith('.html') ? [p] : [];
  });
}
const decode = (s) => s.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;|&#x27;/g, "'");
const textOf = (html) => decode(html.replace(/<script[\s\S]*?<\/script>/g, ' ').replace(/<style[\s\S]*?<\/style>/g, ' ').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ');
const fmt = (iso) => { const [y, m, d] = iso.slice(0, 10).split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };
const isoDate = /^\d{4}-\d{2}-\d{2}$/;
const isoDateTime = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/;
const absUrl = (u) => typeof u === 'string' && u.startsWith(ORIGIN + '/');

function need(file, node, props, label) {
  for (const p of props) {
    const v = p.split('.').reduce((o, k) => (o == null ? o : o[k]), node);
    if (v === undefined || v === null || v === '' || (Array.isArray(v) && !v.length)) errors.push(`${file}: ${label} missing ${p}`);
  }
}

function checkNode(file, n, text, h1) {
  const t = n['@type'];
  stats.byType[t] = (stats.byType[t] || 0) + 1;
  if (n['@context'] !== 'https://schema.org') errors.push(`${file}: ${t} bad @context`);
  switch (t) {
    case 'Organization': need(file, n, ['name', 'url', 'description'], t); break;
    case 'WebSite':
      need(file, n, ['name', 'url', 'potentialAction.target.urlTemplate', 'potentialAction.query-input'], t);
      if (!String(n.potentialAction?.target?.urlTemplate).includes('{search_term_string}')) errors.push(`${file}: SearchAction template lacks {search_term_string}`);
      break;
    case 'BreadcrumbList': {
      need(file, n, ['itemListElement'], t);
      (n.itemListElement || []).forEach((it, i) => {
        if (it.position !== i + 1) errors.push(`${file}: breadcrumb position ${it.position} at index ${i}`);
        need(file, it, ['name', 'item'], 'ListItem');
        if (!absUrl(it.item)) errors.push(`${file}: breadcrumb item not absolute site URL: ${it.item}`);
        if (it.name && !text.includes(it.name)) errors.push(`${file}: breadcrumb name "${it.name}" not visible on page`);
      });
      break;
    }
    case 'ItemList':
      need(file, n, ['name', 'itemListElement'], t);
      (n.itemListElement || []).forEach((it, i) => { if (it.position !== i + 1 || !absUrl(it.url)) errors.push(`${file}: ItemList entry ${i} invalid`); });
      break;
    case 'Article':
      need(file, n, ['headline', 'datePublished', 'dateModified', 'author.name', 'publisher', 'mainEntityOfPage', 'description'], t);
      if (n.headline.length > 110) errors.push(`${file}: Article headline over 110 chars`);
      for (const k of ['datePublished', 'dateModified']) if (!isoDateTime.test(n[k]) && !isoDate.test(n[k])) errors.push(`${file}: Article ${k} not ISO 8601: ${n[k]}`);
      if (h1 && !h1.startsWith(n.headline.replace(/\.\.\.$/, ''))) errors.push(`${file}: Article headline differs from visible h1`);
      if (!text.includes(fmt(n.dateModified))) errors.push(`${file}: dateModified ${n.dateModified} not shown as visible "last verified" date`);
      break;
    case 'JobPosting': {
      need(file, n, ['title', 'description', 'datePosted', 'validThrough', 'hiringOrganization.name', 'jobLocation.address.addressCountry', 'identifier.value', 'employmentType'], t);
      if (!isoDate.test(n.datePosted) && !isoDateTime.test(n.datePosted)) errors.push(`${file}: JobPosting datePosted invalid`);
      if (!isoDateTime.test(n.validThrough)) errors.push(`${file}: JobPosting validThrough invalid: ${n.validThrough}`);
      if (h1 && n.title !== h1) errors.push(`${file}: JobPosting title differs from visible h1`);
      if (!text.includes(fmt(n.validThrough))) errors.push(`${file}: validThrough ${n.validThrough} not visible on page`);
      if (!text.includes(fmt(n.datePosted))) errors.push(`${file}: datePosted ${n.datePosted} not visible on page`);
      if (n.hiringOrganization?.name && !text.includes(n.hiringOrganization.name)) errors.push(`${file}: hiring organisation not visible`);
      if (new Date(n.validThrough) < new Date(process.env.BUILD_DATE || Date.now())) errors.push(`${file}: JobPosting is expired but still emitted`);
      if (/<[^>]*(script|style)/i.test(n.description)) errors.push(`${file}: JobPosting description has script/style`);
      break;
    }
    case 'FAQPage':
      need(file, n, ['mainEntity'], t);
      for (const q of n.mainEntity || []) {
        need(file, q, ['name', 'acceptedAnswer.text'], 'Question');
        if (!text.includes(q.name)) errors.push(`${file}: FAQ question not visible: ${q.name}`);
        if (!text.includes(q.acceptedAnswer.text)) errors.push(`${file}: FAQ answer not visible: ${q.acceptedAnswer.text}`);
      }
      break;
    default: errors.push(`${file}: unexpected @type ${t}`);
  }
}

for (const f of walk(DIST)) {
  const html = readFileSync(f, 'utf8');
  const blocks = [...html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  stats.pages++;
  const rel = f.replace(/\\/g, '/');
  const isExam = rel.includes('/exams/');
  const h1 = (html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/) || [])[1];
  const h1t = h1 ? textOf(h1).trim() : '';
  const text = textOf(html);
  if (isExam && !blocks.length) errors.push(`${rel}: exam page has no JSON-LD`);
  for (const b of blocks) {
    stats.blocks++;
    let json;
    try { json = JSON.parse(b); } catch (e) { errors.push(`${rel}: invalid JSON in JSON-LD: ${e.message}`); continue; }
    checkNode(rel, json, text, isExam ? h1t : null);
  }
  if (isExam) {
    const types = blocks.map((b) => JSON.parse(b)['@type']);
    for (const need of ['Article', 'BreadcrumbList', 'FAQPage']) if (!types.includes(need)) errors.push(`${rel}: exam page lacks ${need}`);
    const closed = /class="chip closed"/.test(html);
    if (closed && types.includes('JobPosting')) errors.push(`${rel}: closed exam still has JobPosting`);
  }
}
const report = { checkedAt: new Date().toISOString(), ...stats, errorCount: errors.length, errors };
mkdirSync('docs/evidence', { recursive: true });
if (!process.env.JSONLD_DIST) writeFileSync('docs/evidence/jsonld-report.json', JSON.stringify(report, null, 2));
console.log(JSON.stringify({ pages: stats.pages, blocks: stats.blocks, byType: stats.byType, errorCount: errors.length }, null, 2));
errors.forEach((e) => console.log('ERROR', e));
process.exit(errors.length ? 1 : 0);
