// The site is a view of the repository (docs/DESIGN.md): everything about
// problems and thresholds is read from it at build time.
//
// Everything in problem.yaml is contributor content. Render it only as escaped
// text, and turn it into a link only through safeUrl().
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(process.cwd(), '..');

const readYaml = <T>(path: string): T => parse(readFileSync(path, 'utf-8')) as T;

export type Status = 'proposed' | 'open' | 'verified' | 'resolved' | 'closed';

export interface Problem {
  id: string;
  title: string;
  status: Status;
  closed_reason?: string;
  statement: string;
  why_it_matters: {
    impact: string;
    beneficiaries: { name: string; how_it_helps: string; public_channel?: string }[];
  };
  prior_art: { summary: string; links?: string[] };
  contract: {
    type: 'reproducible-computation' | 'benchmark' | 'artifact-tests';
    acceptance: string;
  };
  data: { name: string; url: string; license: string }[];
  compute: { estimate?: string };
  difficulty: number | null;
  proposer: string;
  created: string | Date;
  tags: string[];
  parent?: string;
  verification?: { solution: string; pull_request: number; date: string | Date; doi?: string };
  /** Directory in the repository, e.g. "proposals/<id>". */
  dir: string;
}

interface Params {
  project: { repository: string };
  governance: { phase: number };
  admission: { min_approvals: number; min_open_days: number; seed_exception_ids: string[] };
  reviewer: { min_account_age_days: number; min_accepted_contributions: number; min_reputation: number };
  resolution: { challenge_window_days: number };
  collaboration: { lease_hours: number };
  reputation: { points_per_difficulty: number; review_points: number; proposer_share: number };
}

export const params = readYaml<Params>(join(ROOT, 'governance', 'parameters.yaml'));

export const REPO_URL = `https://github.com/${params.project.repository}`;
export const fileUrl = (path: string) => `${REPO_URL}/blob/main/${path}`;
export const treeUrl = (path: string) => `${REPO_URL}/tree/main/${path}`;
export const issuesUrl = (query: string) => `${REPO_URL}/issues?q=${encodeURIComponent(query)}`;

function load(folder: 'problems' | 'proposals'): Problem[] {
  const base = join(ROOT, folder);
  if (!existsSync(base)) return [];
  return readdirSync(base, { withFileTypes: true })
    .filter((e) => e.isDirectory() && existsSync(join(base, e.name, 'problem.yaml')))
    .map((e) => {
      const problem = readYaml<Problem>(join(base, e.name, 'problem.yaml'));
      // Ids become URLs and paths; the validator enforces this, the build checks again.
      if (problem.id !== e.name || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(problem.id)) {
        throw new Error(`${folder}/${e.name}: id must be a slug equal to the directory name`);
      }
      return { ...problem, dir: `${folder}/${e.name}` };
    });
}

const ORDER: Status[] = ['open', 'proposed', 'verified', 'resolved', 'closed'];

export function allProblems(): Problem[] {
  const admitted = load('problems');
  const ids = new Set(admitted.map((p) => p.id));
  return [...admitted, ...load('proposals').filter((p) => !ids.has(p.id))].sort(
    (a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status) || a.title.localeCompare(b.title),
  );
}

/** The "Admission: <id>" issues of the seed problems, a closed set (GOVERNANCE.md). */
const SEED_ISSUES: Record<string, number> = {
  'spain-ica-reference-implementation': 1,
  'reproduce-mauerer-2019-party-intercepts': 2,
  'reproduce-fatke-2019-power-law-budgets': 3,
  'hoerzer-2014-frozen-weights': 4,
};

export const isSeed = (p: Problem) => params.admission.seed_exception_ids.includes(p.id);

/** Where people act on a problem: its board once admitted, else its admission discussion. */
export function discussionUrl(p: Problem): string {
  if (p.status !== 'proposed') return issuesUrl(`is:issue "[board] ${p.id}" in:title`);
  if (!isSeed(p)) return `${REPO_URL}/pulls?q=${encodeURIComponent(`is:pr label:proposal ${p.id}`)}`;
  return SEED_ISSUES[p.id] ? `${REPO_URL}/issues/${SEED_ISSUES[p.id]}` : issuesUrl(`is:issue "Admission: ${p.id}" in:title`);
}

/**
 * Active claims on the collaboration boards, written by the site workflow
 * (tools/board.py activity). Absent in local builds.
 */
export function activity(): { people: number; problems: number } | undefined {
  const path = join(ROOT, 'site', 'activity.json');
  if (!existsSync(path)) return undefined;
  try {
    const { people, problems } = JSON.parse(readFileSync(path, 'utf-8'));
    return Number.isInteger(people) && Number.isInteger(problems) ? { people, problems } : undefined;
  } catch {
    return undefined; // an empty or partial file: show no figure rather than fail the build
  }
}

export interface Suggestion {
  number: number;
  title: string;
  state: 'ready' | 'proposed' | 'declined';
}

/**
 * Suggested problems, written by the site workflow (tools/suggestions.py).
 * Titles are contributor content: render them only as escaped text.
 * Absent in local builds.
 */
export function suggestions(): { listed: Suggestion[]; waiting: number } | undefined {
  const path = join(ROOT, 'site', 'suggestions.json');
  if (!existsSync(path)) return undefined;
  try {
    const { listed, waiting } = JSON.parse(readFileSync(path, 'utf-8'));
    const valid = (s: Suggestion) =>
      Number.isInteger(s.number) && typeof s.title === 'string' && ['ready', 'proposed', 'declined'].includes(s.state);
    return Array.isArray(listed) && Number.isInteger(waiting) ? { listed: listed.filter(valid), waiting } : undefined;
  } catch {
    return undefined; // an empty or partial file
  }
}

export function safeUrl(url: string | undefined): string | undefined {
  return url && /^https:\/\/[^\s]+$/i.test(url) ? url : undefined;
}
