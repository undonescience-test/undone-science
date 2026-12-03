# Website

A static [Astro](https://astro.build/) site in English (`/`) and Spanish
(`/es/`). It is a view of the repository: problems come from `proposals/` and
`problems/`, and thresholds from `governance/parameters.yaml`, read when the
site is built.

```
cd site
npm ci
npm run dev       # http://localhost:4321/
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

## Logo

`public/logo.webp` and `public/logo-dark.webp` are the header logo for the
light and dark themes; `public/favicon.png` and `public/apple-touch-icon.png`
are the symbol alone. The colours are navy `#021a31` and coral `#fb4934`.

## Publishing

The site is served at <https://undonescience.github.io/>. GitHub serves that
address from a repository called `undonescience/undonescience.github.io`, so
the `site` workflow builds here and pushes the result there. That repository
holds only generated files: change nothing in it by hand.

One-time setup:

1. Create the public repository `undonescience/undonescience.github.io`.
2. Create an SSH key pair used for nothing else. Add the public key to that
   repository as a deploy key **with write access**, and the private key to
   this repository as the Actions secret `SITE_DEPLOY_KEY`. Delete the local
   copy.
3. Create the repository variable `SITE_PUBLISH` with the value `true`.
4. Run the `site` workflow on `main`.
5. In the Pages repository, check that **Settings → Pages** deploys from the
   `main` branch, folder `/`.
