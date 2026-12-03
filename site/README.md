# Website

A static [Astro](https://astro.build/) site in English (`/`) and Spanish
(`/es/`). It is a view of the repository: problems come from `proposals/` and
`problems/`, and thresholds from `governance/parameters.yaml`, read when the
site is built.

```
cd site
npm ci
npm run dev       # http://localhost:4321/undone-science/
npm run check     # type check
npm run build     # output in dist/
```

Node 22.12 or newer is needed.

## Where the text lives

- Interface and page text: `src/i18n/en.ts` and `src/i18n/es.ts`. The type
  check fails if Spanish is missing an entry.
- Spanish titles and summaries of problems: `src/i18n/problems.es.json`. These
  are unofficial; the canonical statement is the English one in `problem.yaml`.
  A problem without an entry is shown in English.

When a rule changes in the documents, update the pages that describe it in both
languages. Numbers taken from `parameters.yaml` update by themselves.

## Safety and privacy

Everything in `problem.yaml` is contributor content: show it only as escaped
text (never `set:html`), and turn it into a link only through `safeUrl()`.

The site sets no cookies and loads nothing from third parties; fonts are served
with it. Keep it that way.

## Publishing

The `site` workflow builds every change. It publishes nothing until a
maintainer:

1. sets **Settings → Pages → Source** to **GitHub Actions**;
2. creates the repository variable `SITE_PUBLISH` with the value `true`;
3. runs the `site` workflow on `main`.

For a custom domain, set it in **Settings → Pages** and run the workflow again.
