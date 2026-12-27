# Dobre Liczby (szkielet Astro)

Serwis: strona główna + statystyki + blog (Markdown) + Statystyczna Mapa Polski pod `/mapa/`.

## Rozwój
- `npm install`
- `npm run dev` — podgląd lokalny
- `npm run build` — produkcja do `dist/`

## Struktura
- `src/pages/` — strony (index, statystyki, blog)
- `src/content/blog/` — wpisy bloga (.md)
- `public/mapa/` — aplikacja mapy (jeden plik HTML + data.json z pipeline'u)
- `astro.config.mjs` — adres strony (`site`), sitemapa

## Publikacja
1. Zarejestrować domenę (dobreliczby.pl wyglądała na wolną w rejestrze NASK 2026-12-27).
2. Wrzucić repozytorium na GitHub.
3. Podpiąć Cloudflare Pages albo GitHub Pages (build: `npm run build`, output: `dist`).
4. Pipeline danych (GitHub Actions) aktualizuje `public/mapa/data.json`.
