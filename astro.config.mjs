import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// TODO: po rejestracji domeny potwierdzić adres (dobreliczby.pl wygląda na wolną)
export default defineConfig({
  site: 'https://dobreliczby.pl',
  integrations: [sitemap({ customPages: ['https://dobreliczby.pl/mapa/'] })],
});
