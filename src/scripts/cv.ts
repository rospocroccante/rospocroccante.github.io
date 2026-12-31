/** Shows the CV to people. The squares with the robot are the key to the file, see lock.ts. */
import { unlock } from './lock';

const cv = document.querySelector<HTMLElement>('#cv')!;
const part = <T extends HTMLElement>(name: string): T => cv.querySelector<T>(`[data-${name}]`)!;

const box = part<HTMLInputElement>('box');
const check = part<HTMLFormElement>('check');
const squares = part('squares');
const word = part<HTMLInputElement>('word');
const said = part('said');
const pictures = squares.dataset.squares!.split(' ');

let shown = Math.floor(Math.random() * pictures.length);
let inWords = false;
let person = false;

/** Asks with the next picture, or in words for whoever does not see it. */
function ask(words: boolean): void {
  inWords = words;
  said.textContent = '';
  check.reset();
  part('picture').hidden = part('words').hidden = words;
  part('question').hidden = !words;
  if (!words) shown = (shown + 1) % pictures.length;
  squares.style.setProperty('--picture', `url("${pictures[shown]}")`);
  (words ? word : squares.querySelector('input')!).focus({ preventScroll: true });
}

/** The answer as the file was locked with it: a word, or the number of the picture with its squares. */
function answer(): string {
  if (inWords) return word.value.toLowerCase().replace(/\b(an?|the)\b|[^a-z]/g, '');
  return `${shown}:${[...squares.querySelectorAll<HTMLInputElement>(':checked')].map(({ value }) => value)}`;
}

function show({ html, pdf, name }: { html: string; pdf: string; name: string }): void {
  person = box.checked = box.disabled = true;
  check.hidden = true;
  said.textContent = '';
  part('sheet').innerHTML = html;
  const link = part<HTMLAnchorElement>('pdf');
  link.href = `data:application/pdf;base64,${pdf}`;
  link.download = name;
  link.hidden = part('paper').hidden = false;
  link.focus({ preventScroll: true });
}

box.addEventListener('change', () => {
  box.checked = person;
  check.hidden = !check.hidden;
  if (!check.hidden) ask(false);
});

part('another').addEventListener('click', () => ask(false));
part('words').addEventListener('click', () => ask(true));

check.addEventListener('submit', async (event) => {
  event.preventDefault();
  said.textContent = 'Checking';
  check.inert = true;
  try {
    const file = await fetch('/cv.bin');
    if (!file.ok) throw new Error(`/cv.bin answers ${file.status}.`);
    const text = await unlock(new Uint8Array(await file.arrayBuffer()), answer());
    check.inert = false;
    if (text) return show(JSON.parse(text));
    ask(inWords);
    said.textContent = 'That is not right. Please try again.';
  } catch (reason) {
    check.inert = false;
    said.textContent = 'The CV did not load. Please try again.';
    console.warn('The CV stays closed.', reason);
  }
});
