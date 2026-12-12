import { SITE, abs, hubOf, isOpen, isoDate, kindOf, type Exam, type Guide } from './data';
import { answerBlock, faq } from './answer';


export const organizationLd = () => ({
  '@context': 'https://schema.org',
  '@type': 'Organization',
  '@id': abs('/#org'),
  name: SITE.name,
  url: abs('/'),
  description: 'Independent index of Indian government job notifications, each linked to its official source. Not a government website.',
});

export const websiteLd = () => ({
  '@context': 'https://schema.org',
  '@type': 'WebSite',
  '@id': abs('/#website'),
  name: SITE.name,
  url: abs('/'),
  inLanguage: 'en-IN',
  publisher: { '@id': abs('/#org') },
  potentialAction: {
    '@type': 'SearchAction',
    target: { '@type': 'EntryPoint', urlTemplate: abs('/search/') + '?q={search_term_string}' },
    'query-input': 'required name=search_term_string',
  },
});

export const breadcrumbLd = (items: { name: string; path: string }[]) => ({
  '@context': 'https://schema.org',
  '@type': 'BreadcrumbList',
  itemListElement: items.map((it, i) => ({ '@type': 'ListItem', position: i + 1, name: it.name, item: abs(it.path) })),
});

/** JobPosting only for job records while the application window is open and an apply link exists (design.md section 8). */
export function jobPostingLd(e: Exam) {
  if (kindOf(e) !== 'job' || !isOpen(e) || !e.links.apply || !e.dates.notification || e.partial) return null;
  return {
    '@context': 'https://schema.org',
    '@type': 'JobPosting',
    title: e.title_en,
    description: `<p>${answerBlock(e)}</p>`,
    identifier: { '@type': 'PropertyValue', name: e.org.name, value: e.notice_no && e.notice_no !== 'NA' ? e.notice_no : e.id },
    datePosted: isoDate(e.dates.notification),
    validThrough: `${e.dates.apply_end}T23:59:59+05:30`,
    directApply: false,
    employmentType: 'FULL_TIME',
    hiringOrganization: { '@type': 'Organization', name: e.org.name, sameAs: e.org.official_site },
    jobLocation: { '@type': 'Place', address: { '@type': 'PostalAddress', addressCountry: 'IN' } },
    url: abs(`/exams/${e.id}/`),
  };
}

export const articleLd = (e: Exam) => ({
  '@context': 'https://schema.org',
  '@type': 'Article',
  headline: e.displayTitle.length > 110 ? e.displayTitle.slice(0, 107) + '...' : e.displayTitle,
  description: answerBlock(e),
  datePublished: e.first_published,
  dateModified: e.last_verified,
  mainEntityOfPage: abs(`/exams/${e.id}/`),
  author: { '@type': 'Organization', name: SITE.name, url: abs('/how-we-verify/') },
  publisher: { '@id': abs('/#org') },
  inLanguage: 'en-IN',
  isBasedOn: e.links.notification_pdf ?? e.links.official_page,
});

export const faqLd = (e: Exam) => ({
  '@context': 'https://schema.org',
  '@type': 'FAQPage',
  mainEntity: faq(e).map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })),
});

export const itemListLd = (name: string, items: { name: string; path: string }[]) => ({
  '@context': 'https://schema.org',
  '@type': 'ItemList',
  name,
  itemListElement: items.map((it, i) => ({ '@type': 'ListItem', position: i + 1, name: it.name, url: abs(it.path) })),
});

export function examGraph(e: Exam) {
  const crumbs = breadcrumbLd([{ name: 'Home', path: '/' }, { name: hubOf(e).label, path: `/${hubOf(e).slug}/` }, { name: e.displayTitle, path: `/exams/${e.id}/` }]);
  return [jobPostingLd(e), articleLd(e), crumbs, faqLd(e)].filter(Boolean);
}

export function guideGraph(g: Guide) {
  const path = `/guides/${g.id}/`;
  const faqs = g.faq ?? [];
  return [
    {
      '@context': 'https://schema.org', '@type': 'Article',
      headline: g.title_en.length > 110 ? g.title_en.slice(0, 107) + '...' : g.title_en,
      description: g.summary_en, datePublished: g.last_verified, dateModified: g.last_verified,
      mainEntityOfPage: abs(path), author: { '@type': 'Organization', name: SITE.name, url: abs('/how-we-verify/') },
      publisher: { '@id': abs('/#org') }, inLanguage: 'en-IN',
    },
    breadcrumbLd([{ name: 'Home', path: '/' }, { name: 'Documents', path: '/documents/' }, { name: g.title_en, path }]),
    ...(faqs.length ? [{ '@context': 'https://schema.org', '@type': 'FAQPage', mainEntity: faqs.map((f) => ({ '@type': 'Question', name: f.q, acceptedAnswer: { '@type': 'Answer', text: f.a } })) }] : []),
  ];
}