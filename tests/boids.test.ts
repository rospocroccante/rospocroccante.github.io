import { describe, expect, it } from 'vitest';
import { Flock, type Rules } from '../src/flock/flock';

const SKY = { left: 200, right: 1000, top: 100, bottom: 400, depth: 170 };

/** The same numbers on every run. */
function dice(seed = 7): () => number {
  let state = seed;
  return () => (state = (state * 48271) % 2147483647) / 2147483647;
}

function fly(rules: Rules, seconds = 12): Flock {
  const flock = new Flock(300, SKY, dice());
  for (let n = 0; n < 60 * seconds; n++) flock.step(1 / 60, rules, null);
  return flock;
}

/** For each bird the distance to the nearest one, and how much the two fly the same way, from -1 to 1. */
function neighbours(flock: Flock): { far: number; agree: number }[] {
  const { x, y, z, vx, vy, vz } = flock;
  return Array.from({ length: flock.count }, (_, i) => {
    let near = i === 0 ? 1 : 0;
    let least = Infinity;
    for (let j = 0; j < flock.count; j++) {
      const far = Math.hypot(x[i]! - x[j]!, y[i]! - y[j]!, z[i]! - z[j]!);
      if (j !== i && far < least) [near, least] = [j, far];
    }
    const speeds = Math.hypot(vx[i]!, vy[i]!, vz[i]!) * Math.hypot(vx[near]!, vy[near]!, vz[near]!);
    return { far: least, agree: (vx[i]! * vx[near]! + vy[i]! * vy[near]! + vz[i]! * vz[near]!) / speeds };
  });
}

const middle = (numbers: number[]): number => numbers.sort((a, b) => a - b)[numbers.length >> 1]!;

describe('the flock', () => {
  it('flies the way its neighbours fly with the second rule and not without it', () => {
    const differ = (along: number): number =>
      middle(neighbours(fly({ apart: 1, along, together: 1 })).map((bird) => 1 - bird.agree));
    expect(differ(1)).toBeLessThan(0.01);
    expect(differ(0)).toBeGreaterThan(10 * differ(1));
  });

  it('keeps its distance with the first rule', () => {
    const far = (apart: number): number =>
      middle(neighbours(fly({ apart, along: 1, together: 1 })).map((bird) => bird.far));
    expect(far(1)).toBeGreaterThan(2 * far(0));
  });

  it('stays in its sky', () => {
    const flock = fly({ apart: 1, along: 1, together: 1 }, 30);
    for (let i = 0; i < flock.count; i++) {
      expect(Math.abs(flock.x[i]! - 600)).toBeLessThan(600);
      expect(Math.abs(flock.y[i]! - 250)).toBeLessThan(350);
    }
  });

  it('can be put in the middle of its sky', () => {
    const flock = fly({ apart: 1, along: 1, together: 1 }, 3);
    flock.centre();
    const mean = (row: Float32Array): number => row.reduce((sum, n) => sum + n, 0) / row.length;
    expect(mean(flock.x)).toBeCloseTo(600, 1);
    expect(mean(flock.y)).toBeCloseTo(250, 1);
  });

  it('opens around a hawk', () => {
    const flock = fly({ apart: 1, along: 1, together: 1 });
    const close = (at: { x: number; y: number }): number =>
      flock.x.filter((x, i) => Math.hypot(x - at.x, flock.y[i]! - at.y) < 60).length;
    const bird = { x: flock.x[0]!, y: flock.y[0]! };
    const before = close(bird);
    for (let n = 0; n < 45; n++) flock.step(1 / 60, { apart: 1, along: 1, together: 1 }, bird);
    expect(before).toBeGreaterThan(8);
    expect(close(bird)).toBeLessThan(before / 3);
  });
});
