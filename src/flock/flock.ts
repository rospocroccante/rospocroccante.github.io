/** A flock after Craig Reynolds' three rules of 1987. A bird is about seven units long. */

export interface Rules {
  /** Keep away from the birds that are too near. */
  apart: number;
  /** Fly the way the neighbours fly. */
  along: number;
  /** Stay in the middle of the neighbours. */
  together: number;
}

/** The part of the sky that the birds turn back into when they leave it. Depth runs both ways from the middle. */
export interface Sky {
  left: number;
  right: number;
  top: number;
  bottom: number;
  depth: number;
}

export interface Point {
  x: number;
  y: number;
}

const SEES = 58;
const TOO_NEAR = 24;
const SLOWEST = 105;
const FASTEST = 190;
const HARDEST_TURN = 460;
const HAWK_REACH = 150;
const WHIM = 60; // how hard each bird pulls its own way
const WIND = 125;
const GUST = 250; // how far the wind reaches before it turns
const ROOMY = 620; // birds in a sky narrower than this fly slower, or they could not turn in it

export class Flock {
  readonly x: Float32Array;
  readonly y: Float32Array;
  readonly z: Float32Array;
  readonly vx: Float32Array;
  readonly vy: Float32Array;
  readonly vz: Float32Array;

  private columns = 1;
  private rows = 1;
  private layers = 1;
  private time = 0;
  private pace = 1;
  private odd = 0;
  /** The birds in the order of their cells. Those of cell `c` stand from `start[c]` to `start[c + 1]`. */
  private readonly order: Int32Array;
  private readonly cells: Int32Array;
  private start = new Int32Array(1);

  constructor(
    readonly count: number,
    private sky: Sky,
    private readonly random: () => number = Math.random,
  ) {
    const row = (): Float32Array => new Float32Array(count);
    [this.x, this.y, this.z] = [row(), row(), row()];
    [this.vx, this.vy, this.vz] = [row(), row(), row()];
    this.order = new Int32Array(count);
    this.cells = new Int32Array(count);
    this.resize(sky);

    const middle = { x: sky.left + 0.68 * (sky.right - sky.left), y: (sky.top + sky.bottom) / 2 };
    const spread = 16 * Math.cbrt(count);
    const off = (): number => (this.random() + this.random() - 1) * spread;
    for (let i = 0; i < count; i++) {
      this.x[i] = middle.x + off() * 2.4;
      this.y[i] = middle.y + off() * 0.6;
      this.z[i] = off();
      const heading = Math.PI + 1.2 * (this.random() - 0.5);
      this.vx[i] = SLOWEST * Math.cos(heading);
      this.vz[i] = SLOWEST * Math.sin(heading);
    }
  }

  resize(sky: Sky): void {
    this.sky = sky;
    this.columns = Math.ceil((sky.right - sky.left) / SEES) + 2;
    this.rows = Math.ceil((sky.bottom - sky.top) / SEES) + 2;
    this.layers = Math.ceil((2 * sky.depth) / SEES) + 2;
    this.start = new Int32Array(this.columns * this.rows * this.layers + 1);
    this.pace = Math.min(1, Math.max(0.55, (sky.right - sky.left) / ROOMY));
  }

  /** Puts the whole flock in the middle of its sky. */
  centre(): void {
    const { left, right, top, bottom } = this.sky;
    const dx = (left + right) / 2 - mean(this.x);
    const dy = (top + bottom) / 2 - mean(this.y);
    for (let i = 0; i < this.count; i++) {
      this.x[i]! += dx;
      this.y[i]! += dy;
    }
  }

  /** Moves every bird. Half of them turn, the other half does so in the next step. The flock opens around `hawk`. */
  step(seconds: number, rules: Rules, hawk: Point | null): void {
    this.time += seconds;
    this.sort();
    for (let i = this.odd; i < this.count; i += 2) this.turn(i, 2 * seconds, rules, hawk);
    this.odd = 1 - this.odd;
    for (let i = 0; i < this.count; i++) {
      this.x[i]! += this.vx[i]! * seconds;
      this.y[i]! += this.vy[i]! * seconds;
      this.z[i]! += this.vz[i]! * seconds;
    }
  }

  private turn(i: number, seconds: number, rules: Rules, hawk: Point | null): void {
    const [x, y, z] = [this.x[i]!, this.y[i]!, this.z[i]!];
    const [vx, vy, vz] = [this.vx[i]!, this.vy[i]!, this.vz[i]!];
    let seen = 0;
    let [mx, my, mz] = [0, 0, 0];
    let [wx, wy, wz] = [0, 0, 0];
    let [ax, ay, az] = [0, 0, 0];

    const column = this.column(x);
    const row = this.row(y);
    const layer = this.layer(z);
    const [front, behind] = [Math.max(0, layer - 1), Math.min(this.layers, layer + 2)];
    for (let c = Math.max(0, column - 1); c <= Math.min(this.columns - 1, column + 1); c++) {
      for (let r = Math.max(0, row - 1); r <= Math.min(this.rows - 1, row + 1); r++) {
        const cell = (c * this.rows + r) * this.layers;
        const end = this.start[cell + behind]!;
        for (let k = this.start[cell + front]!; k < end; k++) {
          const j = this.order[k]!;
          const dx = this.x[j]! - x;
          const dy = this.y[j]! - y;
          const dz = this.z[j]! - z;
          const far = dx * dx + dy * dy + dz * dz;
          if (far > SEES * SEES || j === i) continue;
          seen++;
          mx += dx;
          my += dy;
          mz += dz;
          wx += this.vx[j]!;
          wy += this.vy[j]!;
          wz += this.vz[j]!;
          if (far > TOO_NEAR * TOO_NEAR) continue;
          const push = (rules.apart * 900) / (far + 30);
          ax -= dx * push;
          ay -= dy * push;
          az -= dz * push;
        }
      }
    }
    if (seen > 0) {
      const follow = 3.4 * rules.along;
      const gather = 5 * rules.together;
      ax += (wx / seen - vx) * follow + (mx / seen) * gather;
      ay += (wy / seen - vy) * follow + (my / seen) * gather;
      az += (wz / seen - vz) * follow + (mz / seen) * gather;
    }

    const { left, right, top, bottom, depth } = this.sky;
    const whim = 2.4 * i + (0.7 + 0.1 * (i % 9)) * this.time;
    ax += back(x, left, right) + WHIM * Math.cos(whim);
    ay += back(y, top, bottom) + 0.5 * WHIM * Math.sin(1.3 * whim);
    az += back(z, -depth, depth) + WHIM * Math.sin(whim);

    // The wind blows in waves that come and go. It pulls the flock long and folds it.
    const wave = 3 * Math.sin(0.3 * this.time) + 1.7 * Math.sin(0.19 * this.time + 1) + x / GUST;
    ax += WIND * Math.cos(wave);
    ay += 0.35 * WIND * Math.sin(1.6 * wave + z / 80);
    az += 0.8 * WIND * Math.sin(0.7 * wave + y / 90);

    if (hawk) {
      const dx = x - hawk.x;
      const dy = y - hawk.y;
      const far = Math.hypot(dx, dy) + 1;
      if (far < HAWK_REACH) {
        const fear = (2600 * (1 - far / HAWK_REACH)) / far;
        ax += dx * fear;
        ay += dy * fear;
      }
    }

    const force = Math.hypot(ax, ay, az);
    const most = hawk ? HARDEST_TURN * 1.8 : HARDEST_TURN;
    const share = (force > most ? most / force : 1) * seconds;
    const [nx, ny, nz] = [vx + ax * share, (vy + ay * share) * (1 - 0.5 * seconds), vz + az * share];
    const speed = Math.hypot(nx, ny, nz) + 1e-6;
    const kept = (this.pace * Math.min(FASTEST, Math.max(SLOWEST, speed / this.pace))) / speed;
    this.vx[i] = nx * kept;
    this.vy[i] = ny * kept;
    this.vz[i] = nz * kept;
  }

  /** Sorts the birds by cell, so that each one only looks at the cells around it. */
  private sort(): void {
    const { start, order, cells } = this;
    start.fill(0);
    for (let i = 0; i < this.count; i++) {
      const cell = (this.column(this.x[i]!) * this.rows + this.row(this.y[i]!)) * this.layers + this.layer(this.z[i]!);
      cells[i] = cell;
      start[cell]!++;
    }
    for (let c = 1; c < start.length; c++) start[c]! += start[c - 1]!;
    for (let i = 0; i < this.count; i++) order[--start[cells[i]!]!] = i;
  }

  private column(x: number): number {
    return clamp(Math.floor((x - this.sky.left) / SEES) + 1, this.columns);
  }

  private row(y: number): number {
    return clamp(Math.floor((y - this.sky.top) / SEES) + 1, this.rows);
  }

  private layer(z: number): number {
    return clamp(Math.floor((z + this.sky.depth) / SEES) + 1, this.layers);
  }
}

/** The harder a bird is outside, the harder it turns back. */
const back = (at: number, from: number, to: number): number => 8 * (at < from ? from - at : at > to ? to - at : 0);

const mean = (row: Float32Array): number => row.reduce((sum, n) => sum + n, 0) / row.length;

const clamp = (n: number, size: number): number => (n < 0 ? 0 : n >= size ? size - 1 : n);
