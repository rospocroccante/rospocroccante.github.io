/**
 * Turns the thing in each photograph. Its film goes all the way round, with a picture for each degree.
 * A pointer that moves sideways over the photograph turns the thing, and so does a finger. On a touch screen the thing
 * also goes once round while it crosses the screen. When the hand lets go, the front of the thing comes back.
 */
import { lessMotion, loop, onScreen, Spring } from './kit';

const ROUND = 360;
const GROUP = 12; // a picture needs the ones before it in its group, so a group is decoded as a whole
const AHEAD = [0, 0.05, 0.1]; // the next moments, in seconds, that are decoded in advance
const REACH = 800; // CSS pixels. The thing goes round once in this distance, or in the width of a smaller photograph.
const FILM: VideoDecoderConfig = {
  codec: 'vp09.00.40.08',
  colorSpace: { primaries: 'bt709', transfer: 'iec61966-2-1', matrix: 'bt709', fullRange: false },
  hardwareAcceleration: 'prefer-software', // it answers at once
  optimizeForLatency: true,
};

const touch = matchMedia('(hover: none)').matches;
const { connection } = navigator as Navigator & { connection?: { saveData: boolean } };

if (!lessMotion() && !connection?.saveData && 'VideoDecoder' in window) {
  const { supported } = await VideoDecoder.isConfigSupported(FILM);
  if (supported) for (const root of document.querySelectorAll<HTMLElement>('[data-turn]')) void turn(root);
}

async function turn(root: HTMLElement): Promise<void> {
  const canvas = document.createElement('canvas');
  const stop = (reason: unknown): void => {
    canvas.remove();
    console.warn('This photograph stays still.', reason);
  };
  const film: EncodedVideoChunk[] = [];
  await (touch ? onScreen(root) : new Promise((resolve) => root.addEventListener('pointermove', resolve, { once: true })));
  try {
    root.append(canvas);
    play(root, canvas, film, stop);
    const path = `/turns/${touch ? 'small/' : ''}${root.dataset.turn}.ivf`;
    for await (const picture of pictures(path)) film[picture.timestamp] = picture;
  } catch (reason) {
    stop(reason);
  }
}

/** The pictures of a film as they come in, the front of the thing first. Their time is the degree that they show. */
async function* pictures(path: string): AsyncGenerator<EncodedVideoChunk> {
  const answer = await fetch(path);
  if (!answer.ok || !answer.body) throw new Error(`${path} answers ${answer.status}.`);
  const reader = answer.body.getReader();
  let start = 32; // the head of the file
  let rest = new Uint8Array();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const bytes = new Uint8Array(rest.length + value.length);
    bytes.set(rest);
    bytes.set(value, rest.length);
    const view = new DataView(bytes.buffer);
    // In front of each picture there are twelve bytes: its size, and its time.
    while (start + 12 <= bytes.length && start + 12 + view.getUint32(start, true) <= bytes.length) {
      const end = start + 12 + view.getUint32(start, true);
      const timestamp = view.getUint32(start + 4, true);
      yield new EncodedVideoChunk({ type: timestamp % GROUP ? 'delta' : 'key', timestamp, data: bytes.subarray(start + 12, end) });
      start = end;
    }
    rest = bytes.slice(start);
    start = Math.max(start - bytes.length, 0);
  }
}

function play(root: HTMLElement, canvas: HTMLCanvasElement, film: EncodedVideoChunk[], stop: (reason: unknown) => void): void {
  const pen = canvas.getContext('2d', { alpha: false });
  if (!pen) throw new Error('This browser gives no canvas.');
  const thing = new Spring(0, 12); // how many degrees it has turned
  const steer = hand(root);
  const ready = new Map<number, VideoFrame>();
  let soon: number[] = []; // the groups that are needed, the first one most
  let decoder: VideoDecoder | undefined;
  let busy = false;
  let drawn = '';

  const come = (group: number): boolean => film[(group + 1) * GROUP - 1] !== undefined;

  const decode = async (): Promise<void> => {
    if (busy) return;
    busy = true;
    const next = (): number | undefined => soon.find((group) => come(group) && !ready.has((group + 1) * GROUP - 1));
    try {
      for (let group = next(); group !== undefined; group = next()) {
        if (!decoder) {
          decoder = new VideoDecoder({ output: (picture) => ready.set(picture.timestamp, picture), error: stop });
          decoder.configure(FILM);
        }
        for (const picture of film.slice(group * GROUP, (group + 1) * GROUP)) decoder.decode(picture);
        await decoder.flush();
      }
    } catch {
      // It was closed on the way.
    }
    busy = false;
  };

  const free = (): void => {
    if (decoder?.state === 'configured') decoder.close();
    decoder = undefined;
    keep([]);
  };

  const keep = (groups: number[]): void => {
    for (const [degree, picture] of ready) {
      if (groups.includes(Math.floor(degree / GROUP))) continue;
      picture.close();
      ready.delete(degree);
    }
  };

  const move = (seconds: number): void => {
    if (!canvas.isConnected) return free(); // something was wrong with the film
    const { goal, held } = steer(seconds);
    thing.goal = goal;
    thing.stiff = held ? 12 : 6;
    if (come(group(thing.after(seconds)))) thing.move(seconds); // else it waits for the film
    if (thing.at === goal && goal % ROUND === 0) {
      // The photograph shows the front too, and it is sharper.
      canvas.classList.remove('on');
      if (!held) free();
      return;
    }
    const next = [...AHEAD.map((time) => thing.after(time)), thing.at + GROUP, thing.at - GROUP];
    soon = [...new Set(next.map(group))];
    keep(soon);
    void decode();
    draw();
  };

  /** Draws the picture that is nearest, and over it as much of the one on the other side as the thing is off. */
  const draw = (): void => {
    const near = [...ready.keys()].map((degree) => ({ degree, off: apart(degree, thing.at) })).sort((a, b) => a.off - b.off);
    const [first, second] = near;
    if (!first) return;
    const share = second && first.off + second.off < 1.001 ? first.off : 0;
    const now = `${first.degree} ${share}`;
    canvas.classList.add('on');
    if (now === drawn) return;
    drawn = now;
    const under = ready.get(first.degree)!;
    const { displayWidth: width, displayHeight: height } = under;
    if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
    pen.globalAlpha = 1;
    pen.drawImage(under, 0, 0);
    if (!share) return;
    pen.globalAlpha = share;
    pen.drawImage(ready.get(second!.degree)!, 0, 0);
  };

  loop(root, move, free);
}

/** How far the hand has turned the thing, in whole degrees, because between two of them a picture is not sharp. */
function hand(root: HTMLElement): (seconds: number) => { goal: number; held: boolean } {
  let turned = 0;
  let x: number | undefined; // the pointer, while it is over the photograph
  let y = scrollY;
  let still = 0; // seconds without a scroll

  const follow = (event: PointerEvent): void => {
    if (x !== undefined) turned += ((event.clientX - x) / Math.min(root.clientWidth, REACH)) * ROUND;
    x = event.clientX;
  };
  const leave = (): void => {
    x = undefined;
  };
  root.addEventListener('pointermove', follow);
  root.addEventListener('pointerleave', leave);
  root.addEventListener('pointercancel', leave);

  return (seconds) => {
    if (touch) {
      still = scrollY === y ? still + seconds : 0;
      turned += ((scrollY - y) / (innerHeight + root.clientHeight)) * ROUND;
      y = scrollY;
    }
    const held = x !== undefined || (touch && still < 0.2);
    if (!held) turned = ROUND * Math.round(turned / ROUND);
    return { goal: Math.round(turned), held };
  };
}

const group = (degrees: number): number => Math.floor((((degrees % ROUND) + ROUND) % ROUND) / GROUP);

/** The degrees between two sides of the thing, the short way round. */
const apart = (a: number, b: number): number => Math.abs(((((a - b) % ROUND) + ROUND * 1.5) % ROUND) - ROUND / 2);
