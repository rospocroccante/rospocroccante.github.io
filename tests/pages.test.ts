/** Builds the site and opens each page in Chrome. */
import { readdirSync, readFileSync } from 'node:fs';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { build, preview } from 'astro';
import { chromium, type Browser, type BrowserContextOptions, type Page } from 'playwright-core';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';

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
  browser = await chromium.launch({ channel: 'chrome' });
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
      await eachPhoto(page, (photo) => photo.locator('canvas').waitFor({ state: 'attached' }));
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    });
    expect(complaints).toEqual([]);
  }, 60_000);
});

describe.concurrent('a photograph', () => {
  it.each(PHOTOGRAPHED)('of %s has all its frames', (id) => {
    expect(readdirSync(`public/reels/${id}`).length).toBe(31);
  });

  it('turns with the pointer', async () => {
    await visit('/projects/lurkd/', { viewport: DESKTOP }, async (page) => {
      const picture = page.locator('.picture');
      await picture.locator('canvas').waitFor({ state: 'attached' });
      const lookAt = async (x: number): Promise<string> => {
        await picture.hover({ position: { x, y: 300 } });
        await page.waitForTimeout(1200);
        return (await picture.screenshot({ type: 'png' })).toString('base64');
      };
      const left = await lookAt(20);
      expect(await lookAt(1370)).not.toBe(left);
      expect(await lookAt(20)).toBe(left);
    });
  }, 30_000);

  it('stays still for a reader who asked for less motion', async () => {
    await visit('/', { viewport: DESKTOP, reducedMotion: 'reduce' }, async (page) => {
      await eachPhoto(page, async (photo) => {
        await seen(photo);
        expect(await photo.locator('[data-turn] canvas').count()).toBe(0);
      });
    });
  }, 30_000);

  it('stays when its frames do not come', async () => {
    const complaints = await visit('/projects/lurkd/', { viewport: DESKTOP }, async (page) => {
      await page.route('**/reels/**', (route) => route.abort());
      await page.reload();
      await page.waitForTimeout(500);
      expect(await page.locator('.picture canvas').count()).toBe(0);
      await seen(page.locator('.picture'));
    });
    expect(complaints.join()).toContain('This photograph stays still.');
  }, 30_000);

  it('goes past a frame that is broken', async () => {
    const complaints = await visit('/projects/lurkd/', { viewport: DESKTOP }, async (page) => {
      await page.route('**/reels/lurkd/2*.avif', (route) => route.fulfill({ body: 'broken' }));
      await page.reload();
      const picture = page.locator('.picture');
      await picture.locator('canvas').waitFor({ state: 'attached' });
      const still = await picture.screenshot();
      await picture.hover({ position: { x: 1370, y: 300 } });
      await page.waitForTimeout(1200);
      expect((await picture.screenshot()).equals(still)).toBe(false);
    });
    expect(complaints).toEqual([]);
  }, 30_000);

  it.each(PAGES)('is on %s without scripts', async (path) => {
    await visit(path, { viewport: DESKTOP, javaScriptEnabled: false }, async (page) => {
      await eachPhoto(page, seen);
    });
  }, 30_000);
});

it('every tile leads to its page, and the way back is there', async () => {
  const complaints = await visit('/', { viewport: DESKTOP }, async (page) => {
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
