import { getCollection } from 'astro:content';
import { LOCALES, type Locale } from '../i18n';

/** Newest first. Drafts are included only by the development server. */
export async function articles(locale: Locale) {
  const all = await getCollection('articles', (a) => import.meta.env.DEV || !a.data.draft);
  const slugs = (l: Locale) => all.filter((a) => a.id.startsWith(`${l}/`)).map((a) => a.id.slice(l.length + 1)).sort();
  // The language switch relies on every article existing in both languages.
  const [first, ...others] = LOCALES.map((l) => slugs(l).join());
  if (others.some((o) => o !== first)) throw new Error('Every article needs a file in both languages');
  return all
    .filter((a) => a.id.startsWith(`${locale}/`))
    .map((a) => ({ slug: a.id.slice(locale.length + 1), entry: a, ...a.data }))
    .sort((a, b) => b.date.getTime() - a.date.getTime());
}
