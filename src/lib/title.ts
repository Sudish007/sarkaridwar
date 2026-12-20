// Display-title normaliser. Pure functions, no imports, so node can run this file directly.
// Never truncates: the stylesheet wraps long titles.

const ADV_ID = '[A-Za-z0-9][\\w\\/().\\-]*';
/** Each rule removes one kind of boilerplate. They run in a loop until the text stops changing. */
const RULES: RegExp[] = [
  /\s*Home \/ Careers\.?$/i,
  /\s*\((?:The online application portal|Online application portal)[\s\S]*$/i,
  /^(?:important\s+notice|public\s+notice|press\s+release|notice)\s*[:\-\u2013]\s*/i,
  // "Advertisement (Adv. No. X) for ..." and "Advt. No. (X) -"
  new RegExp(`^(?:advertisement|advt\\.?|adv\\.?)\\s*(?:nos?\\.?)?\\s*\\(\\s*(?:adv(?:ertisement|t)?\\.?)?\\s*(?:nos?\\.?)?\\s*${ADV_ID}\\s*\\)\\s*[-\\u2013:]?\\s*(?:for\\s+(?:the\\s+)?)?(?=\\S)`, 'i'),
  new RegExp(`^(?:advertisement|advt\\.?)\\s*(?:nos?\\.?)?\\s*${ADV_ID}\\s*[-\\u2013:]\\s+(?=\\S)`, 'i'),
  /^recruitment\s+to\s+the\s+posts?\s+of\s+(?=\S)/i,
  /^recruitment\s+of\s+(?=\S)/i,
  /^information\s+regarding\s+(?=\S)/i,
  /^notice\s+for\s+(?=\S)/i,
  /^regarding\s+(?=\S)/i,
  /\s*[-\u2013,]?\s*\(?\bReg\.?\)?\s*$/i,
  /^results?\s*:\s*(?=\S)/i,
  /(?<=\w{3})\.\s*$/,
];

// Acronyms kept upper-case when an ALL-CAPS title is converted to sentence case.
const ACRONYMS = new Set(['PET','PMT','PST','SSC','UPSC','CBT','CEE','NTA','RRB','RRC','IBPS','SBI','UGC','NET','CTET','TET','DV','DME','GD','JE','SI','ASI','AE','AEE','ICMR','DRDO','ISRO','AIIMS','BPSC','UPPSC','MPSC','HSSC','RSMSSB','OSSC','TNPSC','KPSC','APPSC','TSPSC','PSC','NHM','NHAI','BSF','CRPF','CISF','ITBP','SSB','NDA','CDS','AFCAT','CAPF','LDC','UDC','MTS','CHSL','CGL','II','III','IV','VI','VII','VIII','IX','XI','XII']);

function sentenceCase(s: string): string {
  const letters = s.replace(/[^A-Za-z]/g, '');
  if (letters.length < 12) return s;
  const upper = letters.replace(/[^A-Z]/g, '').length;
  if (upper / letters.length < 0.7) return s;
  return s.toLowerCase().replace(/\(?[a-z][a-z.]*\)?/g, (w) => {
    const core = w.replace(/[()]/g, '');
    if (ACRONYMS.has(core.toUpperCase()) || (w.startsWith('(') && w.endsWith(')') && core.length <= 5 && !core.includes('.'))) return w.toUpperCase();
    return w;
  });
}

export function displayTitle(raw: string, _ctx?: { org?: string; year?: number | null }): string {
  const cleaned = raw.replace(/\s+/g, ' ').trim();
  let s = cleaned;
  for (let i = 0; i < 6; i++) {
    const before = s;
    for (const r of RULES) s = s.replace(r, '').trim();
    if (s === before) break;
  }
  s = sentenceCase(s);
  const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
  if (s.length < 12) {
    // Too little left: keep the original, only dropping the crumb and portal text.
    const light = cleaned.replace(RULES[0], '').replace(RULES[1], '').trim();
    return cap(light || cleaned);
  }
  return cap(s);
}

/** Key for grouping near-duplicate notices: lower-cased display title without the organisation name and advert numbers. */
export function titleKey(raw: string, org?: string): string {
  let s = displayTitle(raw).toLowerCase();
  s = s.replace(/\b(?:advertisement|advt|adv)\.?\s*(?:nos?\.?)?\s*-?\s*[\w\/-]*\d[\w\/-]*/g, ' ');
  s = s.replace(/\b\d+(?:\/\d+)+\b/g, ' ');
  if (org) {
    const o = org.toLowerCase().trim();
    if (o) s = s.split(o).join(' ');
  }
  return s.replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

/** Removes Devanagari from bilingual titles (whole parenthesised groups first), collapses a repeated year and tidies leftovers. */
export function stripDeva(s: string): string {
  s = s.replace(/\([^)]*[\u0900-\u097f][^)]*\)/g, ' ');
  s = s.replace(/[\u0900-\u097f][\u0900-\u097f\s,.:;()\u2013\-'"]*/g, ' ');
  s = s.replace(/(\b20\d\d\b)((?:(?!\b20\d\d\b)[^])*?)\s+\1\b/, '$1$2');
  return s.replace(/\s+/g, ' ').replace(/\(\s*\)/g, '').replace(/[\s,:;(\-\u2013|/]+$/, '').replace(/^[\s,:;)\-\u2013|/]+/, '').trim();
}