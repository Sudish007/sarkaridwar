import { pageUrls, urlset, xml } from '../lib/urls';
export const GET = () => xml(urlset(pageUrls()));
