import { fmtDate, isOpen, daysUntil, kindOf, type Exam, type Kind } from './data';

/** Noun used in answer-first sentences for kinds other than job. */
const NOUN: Record<Exclude<Kind, 'job'>, string> = {
  result: 'result notice',
  'admit-card': 'admit card notice',
  'answer-key': 'answer key notice',
  syllabus: 'syllabus document',
  admission: 'admission notification',
  scholarship: 'scholarship notice',
  yojana: 'scheme notice',
};
const officialHost = (e: Exam) => new URL(e.links.notification_pdf ?? e.links.official_page ?? e.links.official_site).hostname;

/** Answer block text, built from validated fields only. Never invents a value. */
export function answerBlock(e: Exam): string {
  const kind = kindOf(e);
  if (kind !== 'job') return otherAnswer(e, kind);
  const parts: string[] = [];
  const noticeNo = e.notice_no && e.notice_no !== 'NA' ? ` (Notice No. ${e.notice_no})` : '';
  parts.push(`${e.org.name} has published the notification for ${e.title_en}${noticeNo}.`);
  if (e.total_vacancies != null) parts.push(`The notification states ${e.total_vacancies} vacancies.`);
  if (e.dates.apply_end) {
    const n = daysUntil(e.dates.apply_end);
    parts.push(n >= 0
      ? `The last date to apply online is ${fmtDate(e.dates.apply_end)}.`
      : `The last date to apply was ${fmtDate(e.dates.apply_end)}; applications are closed.`);
  }
  if (e.dates.exam) parts.push(`The examination is scheduled to start on ${fmtDate(e.dates.exam)}.`);
  parts.push(`Details below are taken from the official notification and were last checked on ${fmtDate(e.last_verified)}.`);
  return parts.join(' ');
}

/** Answer for result, admit card, answer key, syllabus and admission records. Only states fields the record holds. */
function otherAnswer(e: Exam, kind: Exclude<Kind, 'job'>): string {
  const parts: string[] = [`${e.org.name} has published a ${NOUN[kind]}: ${e.title_en}.`];
  if (e.dates.notification) parts.push(`The notice is dated ${fmtDate(e.dates.notification)}.`);
  if (kind === 'result' && e.dates.result) parts.push(`The result date given is ${fmtDate(e.dates.result)}.`);
  if (kind === 'admit-card' && e.dates.admit_card) parts.push(`The admit card date given is ${fmtDate(e.dates.admit_card)}.`);
  if (e.dates.exam) parts.push(`The examination date given is ${fmtDate(e.dates.exam)}.`);
  if (kind === 'admission' && e.dates.apply_end) {
    parts.push(daysUntil(e.dates.apply_end) >= 0
      ? `The last date to apply is ${fmtDate(e.dates.apply_end)}.`
      : `The last date to apply was ${fmtDate(e.dates.apply_end)}; applications are closed.`);
  }
  parts.push(`The official link is on this page. Details were last checked against the official source on ${fmtDate(e.last_verified)}.`);
  return parts.join(' ');
}
function otherFaq(e: Exam, kind: Exclude<Kind, 'job'>): { q: string; a: string }[] {
  const out: { q: string; a: string }[] = [];
  if (kind === 'result' && e.dates.result) out.push({ q: 'What is the result date?', a: `The notice gives ${fmtDate(e.dates.result)}.` });
  if (kind === 'admit-card' && e.dates.admit_card) out.push({ q: 'When is the admit card date?', a: `The notice gives ${fmtDate(e.dates.admit_card)}.` });
  if (e.dates.exam) out.push({ q: `When is the ${e.title_en} exam?`, a: `The notice gives ${fmtDate(e.dates.exam)} as the examination date.` });
  if (kind === 'admission' && e.dates.apply_end) out.push({ q: 'What is the last date to apply?', a: `${fmtDate(e.dates.apply_end)}${isOpen(e) ? '.' : '. Applications are now closed.'}` });
  out.push({ q: 'Where is the official notice?', a: `Use the official link on this page (${officialHost(e)}).` });
  return out;
}
export function faq(e: Exam): { q: string; a: string }[] {
  const kind = kindOf(e);
  if (kind !== 'job') return otherFaq(e, kind);
  const out: { q: string; a: string }[] = [];
  if (e.dates.apply_end) out.push({
    q: `What is the last date to apply for ${e.title_en}?`,
    a: isOpen(e) ? `${fmtDate(e.dates.apply_end)}${e.evidence['dates.apply_end']?.quote.match(/\d{1,2}:\d{2}\s*[AP]M/i) ? ' (see the notification for the exact closing time)' : ''}.`
      : `${fmtDate(e.dates.apply_end)}. Applications are now closed.`,
  });
  if (e.dates.exam) out.push({ q: `When is the ${e.title_en} exam?`, a: `The notification gives ${fmtDate(e.dates.exam)} as the date of commencement of the examination.` });
  if (e.total_vacancies != null) out.push({ q: `How many vacancies are there?`, a: `The notification states ${e.total_vacancies} vacancies in total.` });
  if (e.age.max != null || e.age.min != null) out.push({ q: 'What is the age limit?', a: `See the Key facts table. The age limit is counted as on ${fmtDate(e.age.as_on)}; check the notification for relaxations.` });
  out.push({ q: 'Where do I apply?', a: e.links.apply ? `Use the official application link on this page (${new URL(e.links.apply).hostname}).` : 'Use the official notification link on this page.' });
  return out.slice(0, 6);
}
