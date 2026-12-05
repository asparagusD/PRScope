// The site's documentation: Markdown files in src/content/docs, read at build time (glob
// loader) against a typed schema. The pages render into DocsLayout.astro; nothing in them
// runs in the browser.
import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
import { SECTIONS } from './lib/docs';

const docs = defineCollection({
  loader: glob({ pattern: '*.md', base: './src/content/docs' }),
  schema: z.object({
    /** The page's heading and its name in the navigation. */
    title: z.string().min(1).max(60),
    /** Its place in the navigation, across all sections; unique (lib/docs.ts checks). */
    order: z.number().int().positive(),
    /** One or two sentences: the page's description and its line on the docs index. */
    summary: z.string().min(1).max(240),
    /** The navigation group it sits in. */
    section: z.enum(SECTIONS),
  }),
});

export const collections = { docs };
