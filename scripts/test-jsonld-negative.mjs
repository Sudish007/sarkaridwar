// Proves the JSON-LD validator can fail: mutate copies of the built pages and expect errors.
import { cpSync, mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

const slug = 'exams/upsc-nda-na-exam-i-2027/index.html';
const mutations = {
  'validThrough not visible': (h) => h.replace(/"validThrough":"\d{4}-\d{2}-\d{2}/, '"validThrough":"2031-01-01'),
  'JobPosting missing hiringOrganization': (h) => h.replace(/"hiringOrganization":\{[^}]*\},?/, ''),
  'FAQ answer differs from visible text': (h) => h.replace(/("acceptedAnswer":\{"@type":"Answer","text":")/, '$1Invented. '),
  'invalid JSON': (h) => h.replace('{"@context":"https://schema.org","@type":"Article"', '{"@context":"https://schema.org","@type":"Article",,'),
};
let bad = 0;
for (const [name, fn] of Object.entries(mutations)) {
  const dir = mkdtempSync(join(tmpdir(), 'jld-'));
  cpSync('dist', dir, { recursive: true });
  const f = join(dir, slug);
  const before = readFileSync(f, 'utf8');
  const after = fn(before);
  if (after === before) { console.log('MUTATION DID NOT APPLY:', name); bad++; continue; }
  writeFileSync(f, after);
  const r = spawnSync('node', ['scripts/validate-jsonld.mjs'], { env: { ...process.env, JSONLD_DIST: dir }, encoding: 'utf8' });
  const caught = r.status !== 0;
  console.log(`${caught ? 'CAUGHT ' : 'MISSED '} ${name}`);
  if (!caught) bad++;
  rmSync(dir, { recursive: true, force: true });
}
process.exit(bad ? 1 : 0);
