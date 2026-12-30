import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

/** One Markdown file for each project. Its name is the address of the page and the name of the photograph. */
const projects = defineCollection({
  loader: glob({ pattern: '*.md', base: './src/content/projects' }),
  schema: z.strictObject({
    name: z.string(),
    /** What it does, in one line under the name. */
    line: z.string().max(56),
    /** What the photograph in src/assets/photos shows. A project without one gets the hills with the flock. */
    photo: z.string().optional(),
    /** A dark photograph has white words on it. */
    dark: z.boolean().default(false),
    /** Its place on the home page. */
    place: z.number(),
    /** Its repositories on GitHub. When there are more, `part` says what each one is. */
    code: z.array(z.strictObject({ repo: z.string(), part: z.string().optional() })).min(1),
  }),
});

export const collections = { projects };
