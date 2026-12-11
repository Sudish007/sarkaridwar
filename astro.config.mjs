import { defineConfig } from 'astro/config';
import site from './config/site.json' with { type: 'json' };

export default defineConfig({
  site: site.targets[site.target].origin,
  base: site.targets[site.target].base || '/',
  output: 'static',
  trailingSlash: 'always',
  build: { format: 'directory', inlineStylesheets: 'always' },
  devToolbar: { enabled: false },
});

