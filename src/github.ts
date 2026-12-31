/** What the site shows from the repositories. It is fetched from GitHub when the site is built. */
import type { Element, Root } from 'hast';
import { getImage } from 'astro:assets';
import { hastToHtml, markdownToHast } from 'satteri';
import { GITHUB, OWNER } from './site';

const RAW = `https://raw.githubusercontent.com/${OWNER}`;
const BADGE = /shields\.io|badge\.svg/;

/** What a README may hold here, much as on GitHub. Nothing else gets through: no script, no frame, no style. */
const TAGS = new Set(
  ('a b blockquote br code del details div em h1 h2 h3 h4 h5 h6 hr i img input kbd li ol p picture pre s small span ' +
    'strong sub summary sup table tbody td th thead tr ul').split(' '),
);
const PROPERTIES = new Set('align alt checked className disabled height href src start type width'.split(' '));
const ALIGNED = /^text-align: (left|center|right)$/; // a column of a table

async function text(address: string): Promise<string> {
  const answer = await fetch(address);
  if (!answer.ok) throw new Error(`${address} answers ${answer.status}.`);
  return answer.text();
}

/** The lines that `server.py#L10-L30` stands for, the way GitHub writes it in its links. */
export async function lines(repo: string, place: string): Promise<{ code: string; language: string }> {
  const [, file = '', from, to] = /^(.+)#L(\d+)-L(\d+)$/.exec(place) ?? [];
  const cut = (await text(`${RAW}/${repo}/HEAD/${file}`)).split(/\r?\n/).slice(Number(from) - 1, Number(to));
  const indent = Math.min(...cut.filter((line) => line.trim()).map((line) => line.search(/\S/)));
  return { code: cut.map((line) => line.slice(indent)).join('\n'), language: file.split('.').pop() ?? '' };
}

/** A README as HTML for a page of this site: complete addresses, headings two levels down, and no badges. */
export async function readme(repo: string): Promise<string> {
  const page = markdownToHast(await text(`${RAW}/${repo}/HEAD/README.md`), { features: { gfm: true, rawHtml: true } });
  await tidy(page as Root, repo);
  trim(page as Root);
  return hastToHtml(page);
}

async function tidy(parent: Element | Root, repo: string): Promise<void> {
  for (const node of [...parent.children]) {
    if (node.type !== 'element') continue;
    await tidy(node, repo);
    if (!(await fits(node, repo))) parent.children.splice(parent.children.findIndex((child) => child === node), 1);
  }
}

/** Takes out each heading with nothing left below it, such as the one of a drawing that is not shown here. */
function trim(page: Root): void {
  let below = 0; // what comes after it: the level of a heading, 7 for anything else, 0 at the end
  for (const node of [...page.children].reverse()) {
    if (node.type !== 'element' && !(node.type === 'text' && node.value.trim())) continue;
    const level = node.type === 'element' && /^h[1-6]$/.test(node.tagName) ? Number(node.tagName[1]) : 7;
    if (level < 7 && level >= below) page.children.splice(page.children.indexOf(node), 1);
    else below = level;
  }
}

/** Changes an element for this site. False when it has nothing to show here. */
async function fits(node: Element, repo: string): Promise<boolean> {
  const { tagName, properties, children } = node;
  if (!TAGS.has(tagName)) return false;
  for (const [name, value] of Object.entries(properties)) {
    if (!PROPERTIES.has(name) && !(name === 'style' && ALIGNED.test(String(value)))) delete properties[name];
  }
  const empty = children.every((child) => child.type === 'text' && !child.value.trim());
  switch (tagName) {
    case 'p':
    case 'div':
      return !empty;
    case 'a': {
      const to = new URL(String(properties.href), `${GITHUB}/${repo}/blob/HEAD/README.md`);
      // The reader has no program at 127.0.0.1, and a link is a link to a page.
      if (to.hostname === '127.0.0.1' || !/^https?:$/.test(to.protocol)) Object.assign(node, { tagName: 'span', properties: {} });
      else properties.href = to.href;
      return !empty;
    }
    case 'pre': // GitHub draws these, here they would be a page of arrows
      return !children.some((child) => child.type === 'element' && String(child.properties.className).includes('mermaid'));
    case 'img': {
      const src = new URL(String(properties.src), `${RAW}/${repo}/HEAD/`).href;
      if (BADGE.test(src)) return false;
      const format = /\.(svg|gif)$/.exec(src)?.[1] ?? 'webp'; // a GIF keeps moving
      const picture = await getImage({ src, inferSize: true, format });
      node.properties = { ...picture.attributes, src: picture.src, alt: String(properties.alt ?? ''), loading: 'lazy' };
      if (properties.width) node.properties.width = properties.width;
      return true;
    }
    default:
      if (/^h[1-4]$/.test(tagName)) node.tagName = `h${Number(tagName[1]) + 2}`;
      return true;
  }
}
