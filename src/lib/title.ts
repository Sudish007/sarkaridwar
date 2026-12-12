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
];

export function displayTitle(raw: string, _ctx?: { org?: string; year?: number | null }): string {
  const cleaned = raw.replace(/\s+/g, ' ').trim();
  let s = cleaned;
  for (let i = 0; i < 6; i++) {
    const before = s;
    for (const r of RULES) s = s.replace(r, '').trim();
    if (s === before) break;
  }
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
