/**
 * Turns the thing in each photograph. A reel of frames shows it from one side to the other: the pointer moves through
 * the reel, from the left edge of the picture to the right one. Without a pointer the place of the picture on the
 * screen does. The frames come from coarse to fine, so the thing can turn before the last one is there.
 */
import { lessMotion, loop, onScreen, pointer } from './kit';

const LAST = 30;
const MIDDLE = 15; // the photograph itself is this frame
const HASTE = 7; // how fast the thing follows: the share of the way that it would do in a second

type Reel = Map<number, Blob>;

const { connection } = navigator as Navigator & { connection?: { saveData: boolean } };

if (!lessMotion() && !connection?.saveData) {
  for (const root of document.querySelectorAll<HTMLElement>('[data-turn]')) {
    turn(root).catch((reason: unknown) => console.warn('This photograph stays still.', reason));
  }
}

async function turn(root: HTMLElement): Promise<void> {
  const reel: Reel = new Map();
  const load = async (step: number): Promise<void> => {
    await onScreen(root);
    const missing = Array.from({ length: LAST + 1 }, (_, n) => n).filter((n) => n % step === 0 && !reel.has(n));
    await Promise.all(missing.map(async (n) => reel.set(n, await frame(`/reels/${root.dataset['turn']}/${n}.avif`))));
  };

  await load(15);
  await play(root, reel);
  await load(5);
  await load(1);
}

async function play(root: HTMLElement, reel: Reel): Promise<void> {
  const { width, height } = await createImageBitmap(reel.get(MIDDLE)!); // fails where AVIF is unknown
  const canvas = Object.assign(document.createElement('canvas'), { width, height, hidden: true });
  const screen = canvas.getContext('bitmaprenderer');
  if (!screen) throw new Error('This browser gives no canvas for bitmaps.');
  root.append(canvas);

  const hand = pointer(root);
  let at = MIDDLE;
  let shown = MIDDLE;
  let busy = false;

  const show = async (n: number): Promise<void> => {
    busy = true;
    try {
      screen.transferFromImageBitmap(await createImageBitmap(reel.get(n)!));
      shown = n;
    } catch {
      reel.delete(n); // a broken frame, the ones beside it take its place
    }
    busy = false;
  };

  loop(root, (seconds) => {
    const box = root.getBoundingClientRect();
    const share = hand.at ? hand.at.x / box.width : 1 - (box.top + box.height / 2) / innerHeight;
    const goal = LAST * Math.min(Math.max(share, 0), 1);
    at += (goal - at) * (1 - Math.exp(-HASTE * seconds));
    const nearest = [...reel.keys()].reduce((a, b) => (Math.abs(b - at) < Math.abs(a - at) ? b : a));
    if (!busy && nearest !== shown) void show(nearest);
    // At rest in the middle the photograph shows, which is sharper than its frame.
    canvas.hidden = shown === MIDDLE && Math.abs(goal - at) < 0.1;
  });
}

async function frame(path: string): Promise<Blob> {
  const answer = await fetch(path);
  if (!answer.ok) throw new Error(`${path} answers ${answer.status}.`);
  return answer.blob();
}
