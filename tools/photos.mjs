/**
 * Takes the photographs of the site. Needs Blender and ffmpeg, see README.md.
 *   npm run photos -- lurkd chat
 * A scene in studio/ gives one large photograph for src/assets/photos, and a film for public/turns in which the thing
 * goes once round, with a picture for each degree. What is newer than its scene is not taken again.
 */
import { execFile } from 'node:child_process';
import { mkdir, readdir, readFile, stat, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import sharp from 'sharp';

const DEGREES = 360;
const GROUP = 12; // the first picture of a group stands on its own, so a film can begin at any group
const PART = 60; // Blender takes this many pictures at a time

const run = promisify(execFile);
const at = (path) => fileURLToPath(new URL(`../${path}`, import.meta.url));

const scenes = (await readdir(at('studio'))).filter((file) => file.endsWith('.py') && file !== 'studio.py');
const ids = scenes.map((file) => file.replace('.py', ''));
const asked = process.argv.slice(2);
if (!asked.length || asked.some((id) => !ids.includes(id))) {
  console.error(`Say which ones to take: ${ids.join(' ')}`);
  process.exit(1);
}

await mkdir(at('public/turns/small'), { recursive: true });
for (const id of asked) {
  const film = at(`studio/film/${id}`);
  await mkdir(`${film}/turn`, { recursive: true });
  await take(id, film);
  await develop(id, film);
  console.log(id, 'is ready');
}

/** Has Blender take what is missing. */
async function take(id, film) {
  const scene = await time(at(`studio/${id}.py`));
  const blend = (...what) => run('./blend.sh', [`${id}.py`, ...what], { cwd: at('studio'), maxBuffer: 1e9 });
  if ((await time(`${film}/still.png`)) < scene) await blend(`out=${film}/still.png`);
  for (let first = 0; first < DEGREES; first += PART) {
    const names = Array.from({ length: PART }, (_, n) => `${film}/turn/${String(first + n).padStart(3, '0')}.png`);
    const times = await Promise.all(names.map(time));
    if (Math.min(...times) < scene) await blend(`turn=${film}/turn`, `first=${first}`, `count=${PART}`);
  }
}

/** When a file was written, 0 when there is none. */
async function time(path) {
  return stat(path).then((file) => file.mtimeMs, () => 0);
}

/** From the raw pictures of Blender to the files that the site serves. Phones get the small film. */
async function develop(id, film) {
  const photo = sharp(`${film}/still.png`).webp({ quality: 95, effort: 6, smartSubsample: true });
  await Promise.all([
    photo.toFile(at(`src/assets/photos/${id}.webp`)),
    encode(film, 934, at(`public/turns/${id}.ivf`)),
    encode(film, 640, at(`public/turns/small/${id}.ivf`)),
  ]);
}

async function encode(film, height, path) {
  const raw = `${film}/${height}.ivf`;
  const picture = `scale=-2:${height}:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p`;
  const colour = '-colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -color_range tv';
  const groups = `-g ${GROUP} -keyint_min ${GROUP} -auto-alt-ref 0 -lag-in-frames 0`;
  const codec = `-c:v libvpx-vp9 -b:v 0 -crf 38 -deadline good -cpu-used 1 -row-mt 1 ${groups}`;
  const from = ['-v', 'error', '-y', '-framerate', '60', '-i', `${film}/turn/%03d.png`, '-vf', picture];
  await run('ffmpeg', [...from, ...`-fps_mode passthrough ${colour} ${codec}`.split(' '), raw]);
  await writeFile(path, frontFirst(await readFile(raw)));
}

/**
 * Puts the front of the thing first in the film and then goes back along both sides: group 0, 29, 1, 28 and so on.
 * The thing can start to turn while the rest is on its way. Each picture has its degree in front of it, as its time.
 */
function frontFirst(film) {
  const pictures = [];
  for (let start = 32; start < film.length; start += pictures.at(-1).length) {
    pictures.push(film.subarray(start, start + 12 + film.readUInt32LE(start)));
  }
  if (pictures.length !== DEGREES) throw new Error(`The film has ${pictures.length} pictures.`);
  const groups = DEGREES / GROUP;
  const order = Array.from({ length: groups }, (_, n) => (n % 2 ? groups - (n + 1) / 2 : n / 2));
  const sorted = order.flatMap((group) => pictures.slice(group * GROUP, (group + 1) * GROUP));
  return Buffer.concat([film.subarray(0, 32), ...sorted]);
}
