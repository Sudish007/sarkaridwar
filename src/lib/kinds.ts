// Per-kind presentation: CSS class (tokens --cat-* live in global.css), singular label and an inline SVG icon (24x24, stroke).
import type { Kind } from './data';

export type KindStyle = { cat: string; cls: string; singular: string; icon: string };

export const KINDS: Record<Kind, KindStyle> = {
  job: { cat: 'jobs', cls: 'cat-jobs', singular: 'Job', icon: 'M4 8h16v11H4z M9 8V5h6v3 M4 13h16' },
  result: { cat: 'results', cls: 'cat-results', singular: 'Result', icon: 'M4 4h16v16H4z M8 12.5l3 3 5-6' },
  'admit-card': { cat: 'admit', cls: 'cat-admit', singular: 'Admit Card', icon: 'M3 6h18v12H3z M7 10h6 M7 14h4 M16 10h2' },
  'answer-key': { cat: 'key', cls: 'cat-key', singular: 'Answer Key', icon: 'M7 15a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M10 11h10 M17 11v3 M20 11v2' },
  syllabus: { cat: 'syllabus', cls: 'cat-syllabus', singular: 'Syllabus', icon: 'M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4z M20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z' },
  admission: { cat: 'admission', cls: 'cat-admission', singular: 'Admission', icon: 'M2 9l10-5 10 5-10 5z M6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5' },
  scholarship: { cat: 'scholarship', cls: 'cat-scholarship', singular: 'Scholarship', icon: 'M12 3l2.6 5.3 5.9.9-4.2 4.1 1 5.8L12 16.3 6.7 19.1l1-5.8L3.5 9.2l5.9-.9z' },
  yojana: { cat: 'yojana', cls: 'cat-yojana', singular: 'Yojana', icon: 'M12 21s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.6-7 10-7 10z' },
};

export const kindStyle = (k: Kind): KindStyle => KINDS[k];
