import { defineConfig } from 'astro/config';
import { OWNER } from './src/site';

export default defineConfig({
  site: `https://${OWNER}.github.io`,
  // With the styles in the page Chrome never draws a page before it knows how to move to it.
  build: { inlineStylesheets: 'always' },
  // The pictures of the READMEs, see src/github.ts.
  image: { domains: ['raw.githubusercontent.com'] },
  devToolbar: { enabled: false },
});
