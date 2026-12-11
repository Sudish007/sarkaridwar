import { fmtDate, isOpen, daysUntil, type Exam } from './data';

/** Answer block text, built from validated fields only. Never invents a value. */
export function answerBlock(e: Exam): string {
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

export function faq(e: Exam): { q: string; a: string }[] {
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
