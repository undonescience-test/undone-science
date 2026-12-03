import { defineConfig } from 'astro/config';

// The deploy workflow passes the address GitHub Pages assigns. When the project
// has its own domain, Pages reports it and nothing here needs to change.
export default defineConfig({
  site: process.env.SITE_URL || 'https://undonescience.github.io',
  base: process.env.BASE_PATH ?? '/undone-science',
  trailingSlash: 'always',
  devToolbar: { enabled: false },
});
