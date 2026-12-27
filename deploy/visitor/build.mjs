import { mkdir, readFile, writeFile } from 'node:fs/promises';

const origin = process.env.MEDINEXUS_WIDGET_ORIGIN ?? '';
if (origin.trim() !== origin || !/^https:\/\/[a-z0-9-]+\.onrender\.com$/.test(origin)) {
  throw new Error('Set MEDINEXUS_WIDGET_ORIGIN to the exact Render HTTPS origin.');
}

const template = await readFile(new URL('./index.html', import.meta.url), 'utf8');
const output = new URL('./dist/', import.meta.url);
await mkdir(output, { recursive: true });
await writeFile(new URL('index.html', output), template.replace('__MEDINEXUS_WIDGET_ORIGIN__', origin));
