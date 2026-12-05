// The site's documentation: Markdown files in src/content/docs, read at build time (glob
// loader) against a typed schema. The pages render into DocsLayout.astro; nothing in them
// runs in the browser.
import { readFile } from 'node:fs/promises';
import { defineCollection } from 'astro:content';
import { glob, type Loader } from 'astro/loaders';
import { z } from 'astro/zod';
import demo from './data/demo.json';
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

/** The demo's comments (C11.3): each sample's golden comment, tests/golden/<case>/comment.md,
 *  exactly as the real renderer wrote it, rendered to HTML at build time by Astro's own
 *  Markdown pipeline. `source` keeps the Markdown byte for byte for the page's source view. */
const commentLoader: Loader = {
  name: 'golden-comments',
  async load({ config, renderMarkdown, store }) {
    store.clear();
    for (const entry of demo) {
      const file = new URL(`../../tests/golden/${entry.golden}/comment.md`, config.root);
      const source = await readFile(file, 'utf8');
      store.set({
        id: entry.golden,
        data: { source },
        rendered: await renderMarkdown(source, { fileURL: file }),
      });
    }
  },
};

const comments = defineCollection({
  loader: commentLoader,
  schema: z.object({ source: z.string().min(1) }),
});

export const collections = { docs, comments };
