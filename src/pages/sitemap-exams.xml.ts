import { examUrls, urlset, xml } from '../lib/urls';
export const GET = () => xml(urlset(examUrls()));
