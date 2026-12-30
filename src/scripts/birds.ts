/** BOIDS over the hills: a flock that comes from three rules flies in the sky of the photograph. The pointer is a hawk. */
import { Flock, type Rules, type Sky } from '../flock/flock';
import { lessMotion, loop, pointer, sheet } from './kit';

const RULES: Rules = { apart: 1, along: 1, together: 1 };
const INK = '#15171b';
const HAZE = [0.95, 0.8, 0.6]; // how dark a bird is: the near ones, the ones in the middle, the far ones
const FOCUS = 900; // how strongly a bird shrinks with distance
const TOP = 0.14; // the part of the height of the photograph where the birds fly
const BOTTOM = 0.42;
const WIDE = 700; // in a narrower picture the birds stay closer to the middle

for (const root of document.querySelectorAll<HTMLElement>('[data-birds]')) void start(root);

async function start(root: HTMLElement): Promise<void> {
  const { clientWidth, clientHeight } = root;
  const flock = new Flock(Math.round(Math.min(900, 240 + (clientWidth * clientHeight) / 1200)), skyOf(clientWidth, clientHeight));
  const hawk = pointer(root);
  let time = 0;
  await fly(flock);

  const draw = (): void => {
    const { pen, width, height } = paper;
    pen.clearRect(0, 0, width, height);
    pen.fillStyle = INK;
    outlines(flock, time, width / 2, height / 2).forEach((birds, i) => {
      pen.globalAlpha = HAZE[i]!;
      pen.fill(birds);
    });
  };
  const paper = sheet(root, ({ width, height }) => {
    if (width === 0) return;
    flock.resize(skyOf(width, height));
    draw();
  });
  if (lessMotion()) return;
  loop(root, (seconds) => {
    time += seconds;
    flock.step(seconds, RULES, hawk.at);
    draw();
  });
}

function skyOf(width: number, height: number): Sky {
  const side = width < WIDE ? 0.3 : 0.2;
  return {
    left: side * width,
    right: (1 - side) * width,
    top: TOP * height,
    bottom: BOTTOM * height,
    depth: Math.min(170, 0.2 * width),
  };
}

/** Three seconds of flight before the birds are shown, in pieces, so that the page can answer in between. */
async function fly(flock: Flock): Promise<void> {
  for (let n = 0; n < 120; n++) {
    if (n % 8 === 0) await new Promise((next) => setTimeout(next));
    flock.step(1 / 40, RULES, null);
  }
  flock.centre();
}

/** Every bird as a dart that beats its wings, seen from in front of the point (`middle`, `level`). One path for each part of HAZE. */
function outlines(flock: Flock, time: number, middle: number, level: number): Path2D[] {
  const paths = HAZE.map(() => new Path2D());
  for (let i = 0; i < flock.count; i++) {
    const near = FOCUS / (FOCUS + flock.z[i]!);
    const path = near > 1.05 ? paths[0]! : near > 0.95 ? paths[1]! : paths[2]!;
    const x = middle + (flock.x[i]! - middle) * near;
    const y = level + (flock.y[i]! - level) * near;
    const speed = Math.hypot(flock.vx[i]!, flock.vy[i]!, 0.5 * flock.vz[i]!);
    const dx = (flock.vx[i]! / speed) * near;
    const dy = (flock.vy[i]! / speed) * near;
    const span = 2.3 + 1.3 * Math.sin(17 * time + 2.4 * i);
    path.moveTo(x + 4.2 * dx, y + 4.2 * dy);
    path.lineTo(x - 2.8 * dx - span * dy, y - 2.8 * dy + span * dx);
    path.lineTo(x - 1.3 * dx, y - 1.3 * dy);
    path.lineTo(x - 2.8 * dx + span * dy, y - 2.8 * dy - span * dx);
  }
  return paths;
}
