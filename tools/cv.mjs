/**
 * Locks the CV for the site into public/cv.bin. The answers to the check are its keys: they stay out of this repository,
 * and so does the CV.
 *
 *   npm run cv -- <folder>
 *
 * The folder holds the CV as one .html and one .pdf, and answers.json:
 *
 *   { "word": "...", "pictures": [{ "must": [5, 6], "may": [9] }, ...] }
 *
 * Each picture of src/assets/robots has its squares there, counted from 0 along the rows. The robot only just touches
 * the ones in "may", so they are right either way.
 */
import { readdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { lock } from '../src/scripts/lock.ts';

const [folder] = process.argv.slice(2);
if (!folder) throw new Error('Say where the CV is: npm run cv -- <folder>');

const names = await readdir(folder);
const only = (end) => {
  const [name, ...more] = names.filter((one) => one.endsWith(end));
  if (!name || more.length) throw new Error(`${folder} must hold one ${end} file.`);
  return name;
};
const { word, pictures } = JSON.parse(await readFile(join(folder, 'answers.json'), 'utf8'));
if (!/^[a-z]+$/.test(word)) throw new Error('The word is one word in small letters, because the page reads it like that.');

/** Every way to answer one picture. */
const ways = ({ must, may }) =>
  may.reduce((sets, one) => sets.flatMap((set) => [set, [...set, one]]), [must]).map((set) => set.sort((a, b) => a - b));

const page = await readFile(join(folder, only('.html')), 'utf8');
const text = JSON.stringify({
  // On the site the name of the page is an h1 and the CV an h2, so what stands in it starts at h3.
  html: page
    .slice(page.indexOf('<header>'), page.lastIndexOf('</section>') + '</section>'.length)
    .replace(/(<\/?h)([1-3])/g, (_, tag, level) => tag + (Number(level) + 2)),
  pdf: await readFile(join(folder, only('.pdf')), 'base64'),
  name: only('.pdf'),
});
const file = await lock(text, [word, ...pictures.flatMap((one, n) => ways(one).map((set) => `${n}:${set}`))]);
await writeFile(new URL('../public/cv.bin', import.meta.url), file);
console.log('public/cv.bin', file.length, 'bytes');
