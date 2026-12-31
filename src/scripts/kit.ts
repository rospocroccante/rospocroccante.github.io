/** What the pictures share: when they are on screen, a frame loop, a sharp canvas, the pointer. */
import type { Point } from '../flock/flock';

/** True when the reader asked the system for it. */
export const lessMotion = (): boolean => matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Resolves when `root` has been on screen for a moment, so that what only passes by costs nothing. */
export const onScreen = (root: Element): Promise<void> =>
  new Promise((resolve) => {
    let wait = 0;
    const watch = new IntersectionObserver((entries) => {
      clearTimeout(wait);
      if (!entries.at(-1)?.isIntersecting) return;
      wait = window.setTimeout(() => {
        watch.disconnect();
        resolve();
      }, 250);
    });
    watch.observe(root);
  });

/**
 * Calls `frame` before each repaint while `root` is on screen and the tab is in front.
 * `seconds` is the time since the last call, at most a twentieth of a second. `rest` runs when the calls stop.
 */
export function loop(root: Element, frame: (seconds: number) => void, rest?: () => void): void {
  let request = 0;
  let last = 0;
  let seen = false;

  const step = (now: number): void => {
    request = requestAnimationFrame(step);
    // The time of a frame can lie a little before the call that asked for it.
    frame(Math.min(Math.max(now - last, 0) / 1000, 0.05));
    last = now;
  };
  const update = (): void => {
    cancelAnimationFrame(request);
    if (!seen || document.hidden) return rest?.();
    last = performance.now();
    request = requestAnimationFrame(step);
  };

  new IntersectionObserver((entries) => {
    seen = entries.at(-1)?.isIntersecting ?? false;
    update();
  }).observe(root);
  document.addEventListener('visibilitychange', update);
}

export interface Sheet {
  pen: CanvasRenderingContext2D;
  width: number;
  height: number;
}

/**
 * A canvas that fills `root`, measured in CSS pixels and sharp on every screen.
 * `redraw` runs after each change of size, the first one included.
 */
export function sheet(root: HTMLElement, redraw: (sheet: Sheet) => void): Sheet {
  const canvas = document.createElement('canvas');
  const pen = canvas.getContext('2d');
  if (!pen) throw new Error('This browser gives no 2D canvas.');
  root.append(canvas);
  const made: Sheet = { pen, width: root.clientWidth, height: root.clientHeight };

  new ResizeObserver(() => {
    const scale = Math.min(devicePixelRatio, 2);
    made.width = root.clientWidth;
    made.height = root.clientHeight;
    canvas.width = Math.round(made.width * scale);
    canvas.height = Math.round(made.height * scale);
    pen.setTransform(scale, 0, 0, scale, 0, 0);
    redraw(made);
  }).observe(root);
  return made;
}

/** Where the pointer is over `root`, in CSS pixels, or null. A finger counts once it moves across. */
export function pointer(root: HTMLElement): { at: Point | null } {
  const held: { at: Point | null } = { at: null };
  const move = (event: PointerEvent): void => {
    const box = root.getBoundingClientRect();
    held.at = { x: event.clientX - box.left, y: event.clientY - box.top };
  };
  const leave = (): void => {
    held.at = null;
  };
  root.addEventListener('pointermove', move);
  root.addEventListener('pointerleave', leave);
  root.addEventListener('pointercancel', leave);
  return held;
}

/** A number that a soft spring pulls to its goal: it starts gently and slows down in time. */
export class Spring {
  private speed = 0;
  goal: number;

  /** It has arrived after about 8 / `stiff` seconds. */
  constructor(
    public at: number,
    public stiff: number,
  ) {
    this.goal = at;
  }

  /** Where it will be so many seconds from now. */
  after(seconds: number): number {
    const off = this.at - this.goal;
    return this.goal + (off + (this.speed + this.stiff * off) * seconds) * Math.exp(-this.stiff * seconds);
  }

  move(seconds: number): void {
    const pull = this.speed + this.stiff * (this.at - this.goal);
    this.at = this.after(seconds);
    this.speed = (this.speed - this.stiff * pull * seconds) * Math.exp(-this.stiff * seconds);
    if (Math.abs(this.at - this.goal) > 0.1 || Math.abs(this.speed) > 1) return;
    this.at = this.goal;
    this.speed = 0;
  }
}
