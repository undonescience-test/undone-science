// Help for writing a suggestion, and the list of suggestions already made.
import type { Locale } from '.';

const en = {
  fits: {
    title: 'Does it fit?',
    questions: [
      ['Could somebody check the answer?', 'It helps if there is a clear way to tell whether it is solved.'],
      ['Is there open information to work with?', 'Public data, a published article, an official rule.'],
      ['Can it be done without personal data?', 'This one is a must: nothing about identifiable people.'],
    ],
    unsure: 'Not sure about the first two? Send it anyway and say so.',
  },
  examples: {
    intro: 'Two made-up examples, to show how much detail is enough:',
    items: [
      {
        title: 'Example: checking a figure from a report',
        problem: 'A report says that summers in my region are much hotter than 30 years ago, but it does not show how the figure was worked out.',
        helps: 'Neighbours and local groups who quote the figure would know whether it holds.',
        searched: 'The website of the report and a web search for its title. I found no calculation.',
      },
      {
        title: 'Example: a tool a group needs',
        problem: 'Our association counts birds every month and adds up the totals by hand, with frequent mistakes. We would like a small free program that does it from our table of counts.',
        helps: 'Us and other groups that count in the same way.',
        searched: 'I have not looked.',
      },
    ],
  },
  list: {
    link: 'See what has happened to other suggestions',
    title: 'Suggestions',
    lead: 'What people have suggested, and where each one stands. A person reads them when they can: there is no deadline.',
    states: {
      ready: ['Looking for someone to write the proposal', 'It fits. Someone has to turn it into a proposal with a rule a machine can check.'],
      proposed: ['Turned into a proposal', 'The discussion has a link to the proposal. It still has to be admitted.'],
      declined: ['Not taken forward', 'The discussion says why.'],
    },
    waiting: 'Suggestions not read yet:',
    waitingLink: 'See all suggestions on GitHub',
    none: 'No suggestion has been read yet.',
    unavailable: 'The list could not be loaded.',
    make: 'Suggest a problem',
  },
};

export type SuggestionTexts = typeof en;

const es: SuggestionTexts = {
  fits: {
    title: '¿Encaja?',
    questions: [
      ['¿Podría alguien comprobar la respuesta?', 'Ayuda que haya una forma clara de saber si está resuelto.'],
      ['¿Hay información abierta con la que trabajar?', 'Datos públicos, un artículo publicado, una norma oficial.'],
      ['¿Se puede hacer sin datos personales?', 'Esto es imprescindible: nada sobre personas identificables.'],
    ],
    unsure: '¿Tienes dudas con las dos primeras? Envíala igualmente y dilo.',
  },
  examples: {
    intro: 'Dos ejemplos inventados, para ver cuánto detalle basta:',
    items: [
      {
        title: 'Ejemplo: comprobar una cifra de un informe',
        problem: 'Un informe dice que los veranos en mi comarca son mucho más calurosos que hace 30 años, pero no enseña cómo ha calculado la cifra.',
        helps: 'La gente y las asociaciones de la zona que citan la cifra sabrían si se sostiene.',
        searched: 'La web del informe y una búsqueda con su título. No he encontrado el cálculo.',
      },
      {
        title: 'Ejemplo: una herramienta que necesita un colectivo',
        problem: 'Nuestra asociación cuenta aves cada mes y suma los totales a mano, con errores frecuentes. Querríamos un programa pequeño y gratuito que lo haga a partir de nuestra tabla de conteos.',
        helps: 'A nosotros y a otros grupos que cuentan de la misma forma.',
        searched: 'No he mirado.',
      },
    ],
  },
  list: {
    link: 'Mira qué ha pasado con otras sugerencias',
    title: 'Sugerencias',
    lead: 'Lo que se ha sugerido y en qué punto está cada cosa. Una persona las lee cuando puede: no hay plazo.',
    states: {
      ready: ['Se busca quien redacte la propuesta', 'Encaja. Alguien tiene que convertirla en una propuesta con una regla que una máquina pueda comprobar.'],
      proposed: ['Convertida en propuesta', 'En la conversación está el enlace a la propuesta. Todavía tiene que admitirse.'],
      declined: ['No sigue adelante', 'En la conversación se explica por qué.'],
    },
    waiting: 'Sugerencias aún sin leer:',
    waitingLink: 'Ver todas las sugerencias en GitHub',
    none: 'Todavía no se ha leído ninguna sugerencia.',
    unavailable: 'No se ha podido cargar la lista.',
    make: 'Sugerir un problema',
  },
};

const texts: Record<Locale, SuggestionTexts> = { en, es };
export const suggestionTexts = (locale: Locale) => texts[locale];
