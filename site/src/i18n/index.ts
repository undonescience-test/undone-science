import { en, type Dictionary } from './en';
import { es } from './es';
import summaries from './problems.es.json';
import tagsEs from './tags.es.json';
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
 * The text of a problem in the reader's language. The canonical text is
 * English; a field without a translation is shown in English, and each `*Lang`
 * says which language the returned text is in.
 */
export function localised(problem: Problem, locale: Locale) {
  const all = summaries as Record<string, Translation>;
  const es: Partial<Translation> = locale === 'es' ? (all[problem.id] ?? {}) : {};
  const field = <T>(translated: T | undefined, original: T) =>
    translated ? { text: translated, lang: 'es' as Locale } : { text: original, lang: 'en' as Locale };
  return {
    title: es.title ?? problem.title,
    summary: es.summary,
    lang: (es.title ? 'es' : 'en') as Locale,
    statement: field(es.statement, problem.statement),
    acceptance: field(es.acceptance, problem.contract.acceptance),
    impact: field(es.impact, problem.why_it_matters.impact),
    priorArt: field(es.prior_art, problem.prior_art.summary),
    compute: field(es.compute, problem.compute.estimate),
    beneficiaries: problem.why_it_matters.beneficiaries.map((b, i) => ({
      ...b,
      ...es.beneficiaries?.[i],
      lang: (es.beneficiaries?.[i] ? 'es' : 'en') as Locale,
    })),
    data: problem.data.map((d, i) => ({ ...d, name: es.data?.[i] ?? d.name, lang: (es.data?.[i] ? 'es' : 'en') as Locale })),
  };
}

export const tagLabel = (tag: string, locale: Locale) =>
  (locale === 'es' && (tagsEs as Record<string, string>)[tag]) || tag;

interface Translation {
  title: string;
  summary: string;
  statement?: string;
  acceptance?: string;
  impact?: string;
  prior_art?: string;
  compute?: string;
  beneficiaries?: { name: string; how_it_helps: string }[];
  data?: string[];
}
