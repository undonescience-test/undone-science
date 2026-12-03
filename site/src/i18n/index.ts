import { en, type Dictionary } from './en';
import { es } from './es';
import summaries from './problems.es.json';
import type { Problem } from '../lib/repo';

export const LOCALES = ['en', 'es'] as const;
export type Locale = (typeof LOCALES)[number];

const dictionaries: Record<Locale, Dictionary> = { en, es };
export const dictionary = (locale: Locale) => dictionaries[locale];

export const localeOf = (param: string | undefined): Locale => (param === 'es' ? 'es' : 'en');

/** Value of the [...lang] route parameter: English lives at the root. */
export const langParam = (locale: Locale) => (locale === 'en' ? undefined : locale);
export const localePaths = () => LOCALES.map((l) => ({ params: { lang: langParam(l) } }));

/** Site-relative link. `path` has no leading slash, e.g. "problems/". */
export function href(locale: Locale, path = ''): string {
  const base = import.meta.env.BASE_URL.replace(/\/$/, '');
  return `${base}/${locale === 'en' ? '' : `${locale}/`}${path}`;
}

/**
 * Title and summary in the reader's language. The canonical text is English;
 * `lang` says which language the returned title is in.
 */
export function localised(problem: Problem, locale: Locale) {
  const entry = locale === 'es' ? (summaries as Record<string, { title: string; summary: string }>)[problem.id] : undefined;
  return entry
    ? { title: entry.title, summary: entry.summary, lang: 'es' as Locale }
    : { title: problem.title, summary: undefined, lang: 'en' as Locale };
}
