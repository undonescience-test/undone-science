// Articles are Markdown files, one per language with the same file name:
// src/content/articles/{en,es}/<slug>.md
import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const articles = defineCollection({
  loader: glob({ pattern: '{en,es}/*.md', base: './src/content/articles' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    /** Shown only by the development server. */
    draft: z.boolean().default(false),
  }),
});

export const collections = { articles };
