/**
 * Takes the photographs of the site. Needs Blender, see README.md.
 *   npm run photos -- lurkd chat
 * A scene in studio/ gives one large photograph for src/assets/photos, and the frames for public/reels
 * in which the thing turns.
 */
import { execFile } from 'node:child_process';
import { mkdir, readdir, rm } from 'node:fs/promises';
import { availableParallelism } from 'node:os';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import sharp from 'sharp';

const run = promisify(execFile);
const at = (path) => fileURLToPath(new URL(`../${path}`, import.meta.url));

const scenes = (await readdir(at('studio'))).filter((file) => file.endsWith('.py') && file !== 'studio.py');
const ids = scenes.map((file) => file.replace('.py', ''));
const asked = process.argv.slice(2);
if (!asked.length || asked.some((id) => !ids.includes(id))) {
  console.error(`Say which ones to take: ${ids.join(' ')}`);
  process.exit(1);
}

for (const id of asked) {
  const film = at(`studio/film/${id}`);
  await rm(film, { recursive: true, force: true });
  await mkdir(`${film}/reel`, { recursive: true });
  await run(at('studio/blend.sh'), [`${id}.py`, `out=${film}/still.png`], { cwd: at('studio'), maxBuffer: 1e9 });
  await run(at('studio/blend.sh'), [`${id}.py`, `reel=${film}/reel`], { cwd: at('studio'), maxBuffer: 1e9 });
  await develop(id, film);
}

/** From the raw pictures of Blender to the files that the site serves. */
async function develop(id, film) {
  await sharp(`${film}/still.png`).webp({ quality: 95, effort: 6, smartSubsample: true }).toFile(at(`src/assets/photos/${id}.webp`));
  const reel = at(`public/reels/${id}`);
  await rm(reel, { recursive: true, force: true });
  await mkdir(reel, { recursive: true });
  const frames = (await readdir(`${film}/reel`)).sort();
  sharp.concurrency(1);
  const queue = frames.map((frame, n) => async () => {
    await sharp(`${film}/reel/${frame}`).avif({ quality: 52, effort: 5 }).toFile(`${reel}/${n}.avif`);
  });
  await Promise.all(
    Array.from({ length: availableParallelism() }, async () => {
      for (let work = queue.shift(); work; work = queue.shift()) await work();
    }),
  );
  console.log(id, frames.length, 'frames');
}
