/** Builds the site and opens each page in Chrome. */
import { readdirSync, readFileSync } from 'node:fs';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { build, preview } from 'astro';
import { chromium, type Browser, type BrowserContextOptions, type Page } from 'playwright-core';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { lock, unlock } from '../src/scripts/lock';

const PROJECTS = readdirSync('src/content/projects').map((file) => file.replace('.md', ''));
const PHOTOGRAPHED = PROJECTS.filter((id) => /^photo:/m.test(readFileSync(`src/content/projects/${id}.md`, 'utf8')));
const PAGES = ['/', '/404.html', ...PROJECTS.map((id) => `/projects/${id}/`)];
const DESKTOP = { width: 1440, height: 900 };
const PHONE = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true };

let folder: string;
let server: Awaited<ReturnType<typeof preview>>;
let browser: Browser;

beforeAll(async () => {
  process.env['NODE_ENV'] = 'production';
  folder = await mkdtemp(join(tmpdir(), 'site-'));
  await build({ outDir: folder, logLevel: 'error' });
  server = await preview({ outDir: folder, logLevel: 'error', server: { port: 4399 } });
  // On Linux text changes by a hair once something has moved below it, and the tests compare pictures.
  browser = await chromium.launch({ channel: 'chrome', args: ['--disable-lcd-text'] });
}, 90_000);

afterAll(async () => {
  await browser?.close();
  await server?.stop();
  await rm(folder, { recursive: true, force: true });
});

/** Runs `look` on a page, and returns what the console complained about. */
async function visit(path: string, options: BrowserContextOptions, look: (page: Page) => Promise<void>): Promise<string[]> {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  const complaints: string[] = [];
  page.on('pageerror', (error) => complaints.push(error.message));
  page.on('console', (line) => ['error', 'warning'].includes(line.type()) && complaints.push(line.text()));
  try {
    await page.goto(`http://localhost:${server.port}${path}`);
    await look(page);
  } finally {
    await context.close();
  }
  return complaints;
}

/** Opens what shows only its top: the school projects and the READMEs. */
async function openAll(page: Page): Promise<void> {
  for (const summary of await page.locator('.peek > summary').all()) await summary.click();
}

/** Scrolls to each photograph in turn. */
async function eachPhoto(page: Page, look: (photo: ReturnType<Page['locator']>) => Promise<void>): Promise<void> {
  for (const photo of await page.locator('.photo').all()) {
    await photo.scrollIntoViewIfNeeded();
    await look(photo);
  }
}

/** Waits for the photograph itself, and fails when it does not come. */
const seen = (photo: ReturnType<Page['locator']>): Promise<void> =>
  photo.locator('img').evaluate((image: HTMLImageElement) => image.decode());

describe.concurrent.each([
  ['a desktop', { viewport: DESKTOP }],
  ['a phone', PHONE],
])('on %s', (_, options) => {
  it.each(PAGES)('%s works', async (path) => {
    const complaints = await visit(path, options, async (page) => {
      await openAll(page);
      await eachPhoto(page, async (photo) => {
        if (options !== PHONE) await photo.hover(); // the film comes with the pointer
        await photo.locator('canvas').waitFor({ state: 'attached' });
      });
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0);
    });
    expect(complaints).toEqual([]);
  }, 60_000);
});

describe.concurrent('a photograph', () => {
  it.each(PHOTOGRAPHED)('of %s has a film that goes all the way round', (id) => {
    for (const folder of ['turns', 'turns/small']) {
      const film = readFileSync(`public/${folder}/${id}.ivf`);
      const degrees = new Set<number>();
      // In front of each picture there are its size and its degree.
      for (let at = 32; at < film.length; at += 12 + film.readUInt32LE(at)) degrees.add(film.readUInt32LE(at + 4));
      expect(degrees.size).toBe(360);
    }
  });

  it('goes all the way round with the pointer', async () => {
    const complaints = await visit('/projects/lurkd/', { viewport: DESKTOP }, async (page) => {
      const picture = page.locator('.picture');
      const turnTo = async (degrees: number, canvas: string) => {
        await page.mouse.move(100 + (degrees / 360) * 800, 300, { steps: 20 });
        await picture.locator(canvas).waitFor({ state: 'attached' });
        await page.waitForTimeout(1500);
        return picture.screenshot();
      };
      await page.mouse.move(100, 300);
      const front = await turnTo(0, 'canvas:not(.on)');
      const back = await turnTo(180, 'canvas.on');
      expect(back.equals(front)).toBe(false);
      expect((await turnTo(360, 'canvas:not(.on)')).equals(front)).toBe(true);
      expect((await turnTo(540, 'canvas.on')).equals(back)).toBe(true);
    });
    expect(complaints).toEqual([]);
  }, 30_000);

  it('stays still for a reader who asked for less motion', async () => {
    await visit('/projects/lurkd/', { viewport: DESKTOP, reducedMotion: 'reduce' }, async (page) => {
      const picture = page.locator('.picture');
      await seen(picture);
      await picture.hover({ position: { x: 100, y: 300 } });
      await page.mouse.move(700, 300, { steps: 20 });
      await page.waitForTimeout(500);
      expect(await picture.locator('canvas').count()).toBe(0);
    });
  }, 30_000);

  it.each(['out of reach', 'missing', 'broken'])('stays when its film is %s', async (how) => {
    const complaints = await visit('/projects/lurkd/', { viewport: DESKTOP }, async (page) => {
      const film = readFileSync('public/turns/lurkd.ivf');
      if (how === 'broken') film.fill(7, 50, 5000);
      await page.route('**/turns/**', (route) =>
        how === 'out of reach' ? route.abort() : route.fulfill({ status: how === 'missing' ? 404 : 200, body: film }),
      );
      const picture = page.locator('.picture');
      await picture.hover({ position: { x: 100, y: 300 } });
      await page.mouse.move(700, 300, { steps: 20 });
      await picture.locator('canvas').waitFor({ state: 'detached' });
      await seen(picture);
    });
    expect(complaints.join()).toContain('This photograph stays still.');
  }, 30_000);

  it.each(PAGES)('is on %s without scripts', async (path) => {
    await visit(path, { viewport: DESKTOP, javaScriptEnabled: false }, async (page) => {
      await eachPhoto(page, seen);
    });
  }, 30_000);
});

describe.concurrent('a README', () => {
  it.each([
    ['a desktop', { viewport: DESKTOP }],
    ['a phone', PHONE],
  ])('opens in the window on %s', async (_, options) => {
    const complaints = await visit('/projects/brickgauge/', options, async (page) => {
      const high = () => page.evaluate(() => document.documentElement.scrollHeight / innerHeight);
      const closed = await high();
      await page.locator('.peek > summary').click();
      await page.waitForTimeout(1500);
      const readme = page.getByRole('region', { name: 'README' });
      const { y, height } = (await readme.boundingBox())!;
      expect(y).toBeGreaterThan(0);
      expect(y + height).toBeLessThanOrEqual(options.viewport!.height);
      expect(await high()).toBeLessThan(closed + 1);
      // The rest of it comes with the wheel or the keys.
      await readme.press('End');
      await readme.getByRole('heading', { name: 'Licence' }).waitFor();
      await expect.poll(() => readme.evaluate((e) => e.scrollHeight - e.clientHeight - e.scrollTop)).toBeLessThan(2);
    });
    expect(complaints).toEqual([]);
  }, 30_000);
});

describe.concurrent('the CV', () => {
  it('is on the site, and closed', async () => {
    const file = readFileSync('public/cv.bin');
    for (const word of ['"html"', 'JVBERi']) expect(file.includes(word)).toBe(false); // how a page and a PDF begin
    expect(await unlock(new Uint8Array(file), 'bee')).toBeNull();
  });

  const file = lock(JSON.stringify({ html: '<h4>For people</h4>', pdf: 'JVBERi0=', name: 'cv.pdf' }), ['0:1,6', '1:1,6', '2:1,6', 'bee']);

  /** Opens the check on the home page, with a file that has answers of its own. */
  const check = (look: (page: Page, verify: () => Promise<void>) => Promise<void>): Promise<string[]> =>
    visit('/', { viewport: DESKTOP }, async (page) => {
      const body = Buffer.from(await file);
      await page.route('**/cv.bin', (route) => route.fulfill({ body }));
      await page.getByLabel('I am not a robot').click();
      await look(page, () => page.getByRole('button', { name: 'Verify' }).click());
      expect(await page.getByRole('link', { name: 'Download the PDF' }).getAttribute('download')).toBe('cv.pdf');
    });

  it('opens for whoever finds the robot', async () => {
    const complaints = await check(async (page, verify) => {
      await page.getByLabel('Row 1, column 2').check();
      await verify();
      await page.getByText('That is not right.').waitFor();
      expect(await page.getByText('For people').count()).toBe(0);
      await page.getByLabel('Row 1, column 2').check();
      await page.getByLabel('Row 2, column 3').check();
      await verify();
      await page.getByText('For people').waitFor();
    });
    expect(complaints).toEqual([]);
  }, 30_000);

  it('opens with a word too', async () => {
    const complaints = await check(async (page, verify) => {
      await page.getByRole('button', { name: 'Answer in words' }).click();
      await page.getByRole('textbox').fill('A bee.');
      await verify();
      await page.getByText('For people').waitFor();
    });
    expect(complaints).toEqual([]);
  }, 30_000);
});

it('every tile leads to its page, and the way back is there', async () => {
  const complaints = await visit('/', { viewport: DESKTOP }, async (page) => {
    await openAll(page);
    for (const id of PROJECTS) {
      await page.locator(`.tile[href="/projects/${id}/"]`).click();
      await page.waitForURL(`**/projects/${id}/`);
      await page.goBack();
      await page.waitForURL((address) => address.pathname === '/');
    }
  });
  expect(complaints).toEqual([]);
}, 60_000);

it('the photographer of the hills is named on every page that shows them', async () => {
  for (const path of PAGES) {
    await visit(path, { viewport: DESKTOP }, async (page) => {
      const shown = await page.locator('[data-birds]').count();
      expect(await page.getByText('Sabryardore').count(), path).toBe(shown > 0 ? 1 : 0);
    });
  }
}, 60_000);
