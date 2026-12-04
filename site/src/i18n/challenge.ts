// The problem the maintainer leaves for others: no solution of theirs is sent
// before the date below. The notice disappears after it, or once the problem
// has a verified solution.
import type { Problem } from '../lib/repo';
import type { Locale } from '.';

const ID = 'hoerzer-2014-frozen-weights';
const ENDS = Date.UTC(2027, 1, 1); // 1 February 2027, so 31 January is included

const texts = {
  en: {
    title: 'Open challenge',
    text: 'The maintainer will not submit a solution to this problem before 31 January 2027, to leave it to others. They have a private one that passed the verifier in a local run, and may send it after that date. The first verified solution is the one that counts.',
  },
  es: {
    title: 'Reto abierto',
    text: 'Quien mantiene el proyecto no enviará una solución a este problema antes del 31 de enero de 2027, para dejárselo a otras personas. Tiene una privada que superó el verificador en una ejecución local, y puede enviarla después de esa fecha. Cuenta la primera solución verificada.',
  },
};

export function openChallenge(problems: Problem[], locale: Locale) {
  const problem = problems.find((p) => p.id === ID && (p.status === 'proposed' || p.status === 'open'));
  return problem && Date.now() < ENDS ? { problem, ...texts[locale] } : undefined;
}
