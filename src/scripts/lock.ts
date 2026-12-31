/**
 * A text that only the right answers open. An answer is the key itself, so the file does not hold it, and a page that
 * tries one learns nothing but whether it fits. Each answer opens its own copy of the key to the text.
 *
 * The file: how many copies, a salt, the copies, the text. Both the copies and the text start with their own 12 bytes.
 */
const SALT = 16;
const START = 12;
const COPY = START + 32 + 16;
const ROUNDS = 600_000;

async function keyFrom(answer: string, salt: BufferSource): Promise<CryptoKey> {
  const raw = await crypto.subtle.importKey('raw', new TextEncoder().encode(answer), 'PBKDF2', false, ['deriveKey']);
  const how = { name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ROUNDS };
  return crypto.subtle.deriveKey(how, raw, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}

async function close(data: BufferSource, key: CryptoKey): Promise<Uint8Array[]> {
  const iv = crypto.getRandomValues(new Uint8Array(START));
  return [iv, new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, data))];
}

const open = (data: Uint8Array<ArrayBuffer>, key: CryptoKey): Promise<ArrayBuffer> =>
  crypto.subtle.decrypt({ name: 'AES-GCM', iv: data.subarray(0, START) }, key, data.subarray(START));

export async function lock(text: string, answers: string[]): Promise<Uint8Array> {
  if (answers.length > 255) throw new Error('One byte counts the answers, so there can be 255 at most.');
  const salt = crypto.getRandomValues(new Uint8Array(SALT));
  const raw = crypto.getRandomValues(new Uint8Array(32));
  const key = await crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['encrypt']);
  const copies = await Promise.all(answers.map(async (answer) => close(raw, await keyFrom(answer, salt))));
  const parts = [Uint8Array.of(answers.length), salt, ...copies.flat(), ...(await close(new TextEncoder().encode(text), key))];
  return new Uint8Array(await new Blob(parts as BlobPart[]).arrayBuffer());
}

/** The text, or null when the answer is wrong. */
export async function unlock(file: Uint8Array<ArrayBuffer>, answer: string): Promise<string | null> {
  const first = 1 + SALT;
  const text = first + file[0]! * COPY;
  const mine = await keyFrom(answer, file.subarray(1, first));
  for (let at = first; at < text; at += COPY) {
    const raw = await open(file.subarray(at, at + COPY), mine).catch(() => null);
    if (!raw) continue;
    const key = await crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['decrypt']);
    return new TextDecoder().decode(await open(file.subarray(text), key));
  }
  return null;
}
