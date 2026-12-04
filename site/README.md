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

## Figures on the home page

The counts of open problems and proposals come from the repository. The number
of people with active claims comes from the boards: outside pull requests, the
`site` workflow writes `activity.json` with `tools/board.py activity`, and runs
every hour, so the figure can be an hour or two behind. A count of zero is not
shown. To see it locally, write the file by hand, for example
`{"people": 3, "problems": 2}`.

GitHub turns off scheduled workflows in a public repository after 60 days with
no activity.

## Suggestions

`/suggestions/` lists suggested problems from `suggestions.json`, which the
`site` workflow writes with `tools/suggestions.py`. Only suggestions that a
maintainer has labelled are listed (CONTRIBUTING.md, "Suggestions"). Without the
file, as in a local build, the page links to GitHub. To see it locally, write
the file by hand, for example
`{"listed": [{"number": 1, "title": "Example", "state": "ready"}], "waiting": 2}`.

## Where the text lives

- Interface and page text: `src/i18n/en.ts` and `src/i18n/es.ts`. The type
  check fails if Spanish is missing an entry.
- Spanish text of problems: `src/i18n/problems.es.json` (and tag names in
  `tags.es.json`). These translations are unofficial; the canonical text is the
  English one in `problem.yaml`. A missing field is shown in English. Nothing
  detects a stale translation: when a `problem.yaml` changes, update it by hand.
- Plain-words summaries (what is asked, when it is solved), shown on the problem
  and review pages: `src/i18n/plain.json`.
- The problem the maintainer leaves for others, and until when:
  `src/i18n/challenge.ts`. The notice disappears by itself.

When a rule changes in the documents, update the pages that describe it in both
languages. Numbers taken from `parameters.yaml` update by themselves.

## Articles

`src/content/articles/en/<slug>.md` and `es/<slug>.md`, with the same file
name; the build fails if one language is missing. Front matter: `title`,
`description`, `date` and optionally `draft`. A draft is shown only by
`npm run dev`. Until something is published there is no Articles page and no
link to it. Links inside an article are root paths (`/es/suggest/`).

## Safety and privacy

Everything in `problem.yaml` is contributor content: show it only as escaped
text (never `set:html`), and turn it into a link only through `safeUrl()`.

The site sets no cookies and loads nothing from third parties; fonts are served
with it. Keep it that way.

## Logo

`public/logo-line.webp` and `public/logo-line-dark.webp` are the one-line header
logo for the light and dark themes; `public/favicon.png` and `public/apple-touch-icon.png`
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
