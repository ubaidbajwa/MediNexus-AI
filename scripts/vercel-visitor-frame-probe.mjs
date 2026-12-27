// Usage: node scripts/vercel-visitor-frame-probe.mjs https://<preview>.vercel.app
// Open the printed loopback URL in the same authenticated browser and run
// verifyOffOriginFrame(tab, <preview-origin> + '/hospitals/cedar/widget').
// To test the observed frame-ancestors policy without Vercel authentication or
// browser automation overrides, pass --verify-policy <path-to-chrome>.
import { execFile } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { promisify } from 'node:util';

const run = promisify(execFile);

const origin = process.argv[2] ?? '';
if (origin.trim() !== origin || !/^https:\/\/medinexus-widget-staging-[a-z0-9-]+\.vercel\.app$/.test(origin)) {
  throw new Error('Pass the exact MediNexus widget staging HTTPS origin.');
}
const [mode, browser] = process.argv.slice(3);
if (mode !== undefined && (mode !== '--verify-policy' || !browser)) {
  throw new Error('Use --verify-policy followed by the local Chrome executable path.');
}

const visitor = `${origin}/hospitals/cedar/widget`;
const frameAncestors = "frame-ancestors 'self'";
const headers = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' };
let childRequests = 0;
const server = createServer((request, response) => {
  if (request.method !== 'GET') {
    response.writeHead(404).end();
    return;
  }
  if (request.url === '/') {
    response.writeHead(200, { ...headers, 'Content-Security-Policy': `default-src 'none'; frame-src ${origin}; frame-ancestors 'none'` });
    response.end(`<!doctype html><html lang="en"><meta charset="utf-8">
<title>Unapproved staging iframe parent</title>
<h1>Unapproved staging iframe parent</h1>
<iframe title="Unapproved Cedar widget" width="640" height="420" src="${visitor}"></iframe></html>`);
    return;
  }
  if (request.url === '/policy-child') {
    childRequests += 1;
    response.writeHead(200, { ...headers, 'Content-Security-Policy': frameAncestors });
    response.end(`<!doctype html><title>CSP fixture</title><h1>CSP fixture loaded</h1>
<script>parent.postMessage('medinexus-csp-fixture-loaded', '*');</script>`);
    return;
  }
  if (request.url === '/policy-allowed' || request.url === '/policy-blocked') {
    const sameOrigin = request.url === '/policy-allowed';
    const heading = sameOrigin ? 'Same-origin frame policy parent' : 'Off-origin frame policy parent';
    const child = sameOrigin ? '/policy-child' : `http://localhost:${server.address().port}/policy-child`;
    response.writeHead(200, headers);
    response.end(`<!doctype html><title>${heading}</title><h1>${heading}</h1>
<script>
addEventListener('message', (event) => {
  const child = document.querySelector('iframe');
  if (event.source === child?.contentWindow && event.data === 'medinexus-csp-fixture-loaded') {
    child.dataset.renderState = 'rendered';
  }
});
</script>
<iframe title="Frame policy test child" onload="this.dataset.loadState='loaded'" src="${child}"></iframe>`);
    return;
  }
  response.writeHead(404).end();
});

await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port;
if (mode === undefined) {
  console.log(`http://127.0.0.1:${port}/`);
} else {
  const scratchRoot = resolve(tmpdir());
  const profile = await mkdtemp(join(scratchRoot, 'medinexus-frame-smoke-'));
  try {
    const flags = [
      '--headless', '--disable-gpu', '--disable-background-networking', '--disable-sync',
      '--disable-component-update', '--no-first-run', '--no-default-browser-check',
      `--user-data-dir=${profile}`, '--virtual-time-budget=5000', '--dump-dom',
    ];
    const cases = [
      ['same-origin', `http://localhost:${port}/policy-allowed`, true],
      ['off-origin', `http://127.0.0.1:${port}/policy-blocked`, false],
    ];
    for (const [label, url, expectedRendered] of cases) {
      const previousChildRequests = childRequests;
      const { stdout } = await run(browser, [...flags, url], { timeout: 25000, windowsHide: true });
      if (childRequests <= previousChildRequests || !stdout.includes('data-load-state="loaded"') ||
          stdout.includes('data-render-state="rendered"') !== expectedRendered) {
        throw new Error(`Unexpected Chrome iframe result for ${label}.`);
      }
      console.log(`${label}: ${expectedRendered ? 'rendered' : 'blocked'}`);
    }
  } finally {
    server.close();
    if (dirname(resolve(profile)) === scratchRoot) {
      await rm(profile, { recursive: true, force: true, maxRetries: 4 });
    }
  }
}
