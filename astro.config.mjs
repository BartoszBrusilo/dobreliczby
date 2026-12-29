import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import { readdirSync, readFileSync } from 'node:fs';

// Daty publikacji artykułów bloga do <lastmod> w sitemapie.
const blogDates = {};
for (const file of readdirSync('./src/content/blog')) {
  if (!file.endsWith('.md')) continue;
  const text = readFileSync(`./src/content/blog/${file}`, 'utf8');
  const match = text.match(/^pubDate:\s*(\d{4}-\d{2}-\d{2})/m);
  if (match) blogDates[`https://dobreliczby.pl/blog/${file.replace(/\.md$/, '')}/`] = match[1];
}

export default defineConfig({
  site: 'https://dobreliczby.pl',
  integrations: [sitemap({
    customPages: ['https://dobreliczby.pl/mapa/', 'https://dobreliczby.pl/slonce/'],
    serialize(item) {
      const lastmod = blogDates[item.url];
      if (lastmod) item.lastmod = lastmod;
      return item;
    },
  })],
});
