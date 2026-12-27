// Load this script in a Computer Use browser session, then pass a signed-in
// staging tab from Chrome's Bajwa profile to runVisitorAnswers(tab).
// Use the Vercel connector's authenticated fetch for verifyVisitorHttp.
// See vercel-visitor-frame-probe.mjs for the separate-origin browser check.

const fallback = "I couldn't verify that from the available hospital documents.";
const cedarCitation = 'Cedar Pilot Notice · Help desk location · Page 2';
const mapleCitation = 'Maple Pilot Notice · Help desk location';
const appointmentCitation = 'Maple Pilot Notice · Appointment desk';

function requireSmoke(condition, message) {
  if (!condition) throw new Error(message);
}

function requireStagingOrigin(origin) {
  requireSmoke(
    origin === origin.trim() && /^https:\/\/medinexus-widget-staging-[a-z0-9-]+\.vercel\.app$/.test(origin),
    'Expected the exact MediNexus widget staging origin',
  );
}

async function runVisitorAnswers(tab) {
  const url = new URL(await tab.url());
  requireStagingOrigin(url.origin);
  requireSmoke(url.pathname === '/', 'Open the visitor preview home page first');
  const results = [];
  const frameByHospital = {
    Cedar: tab.playwright.frameLocator('iframe[title="Cedar Hospital visitor assistant"]'),
    Maple: tab.playwright.frameLocator('iframe[title="Maple Hospital visitor assistant"]'),
  };

  const cases = [
    ['Cedar', 'Where is the help desk location?',
      'The help desk is by the west entrance.', cedarCitation, 'Cedar page citation'],
    ['Maple', 'Where is the help desk location?',
      'The help desk is opposite the east lobby.', mapleCitation, 'Maple text citation'],
    ['Maple', 'Where is the appointment desk?',
      'The appointment desk is on the first floor.', appointmentCitation, 'Maple appointment citation'],
    ['Cedar', 'Where is the appointment desk?', fallback, null, 'Cedar tenant isolation'],
    ['Maple', 'Is there a parking garage?', fallback, null, 'Maple fallback clears citation'],
  ];

  for (const [hospital, question, answer, citation, label] of cases) {
    const frame = frameByHospital[hospital];
    const input = frame.getByRole('textbox', { name: 'Ask a visitor question' });
    await input.press('Control+a');
    await input.pressSequentially(question);
    requireSmoke(await input.evaluate(element => element.value) === question, `Input mismatch: ${label}`);
    await frame.getByRole('button', { name: 'Ask', exact: true }).click();
    await frame.getByText(answer, { exact: true }).waitFor({ state: 'visible', timeout: 15000 });
    const source = frame.locator('#citation');
    if (citation === null) {
      requireSmoke(!(await source.isVisible()) && (await source.textContent())?.trim() === '', `Stale citation: ${label}`);
    } else {
      await frame.getByText(`Source: ${citation}`, { exact: true }).waitFor({ state: 'visible', timeout: 5000 });
    }
    results.push(label);
  }

  return ['Same-origin iframes accepted and answered questions', ...results];
}

async function verifyVisitorHttp(fetchPreview, origin) {
  requireStagingOrigin(origin);
  const paths = ['/hospitals/cedar/widget', '/hospitals/maple/widget', '/admin', '/onboarding', '/upload'];
  const responses = await Promise.all(paths.map(path => fetchPreview(`${origin}${path}`)));
  for (const response of responses.slice(0, 2)) {
    const policy = response.headers?.['content-security-policy'] ?? '';
    requireSmoke(response.status === 200 && policy.split(';').some(part => part.trim() === "frame-ancestors 'self'"), 'Widget CSP does not restrict framing to its own origin');
  }
  for (const [index, response] of responses.entries()) {
    if (index >= 2) requireSmoke(response.status === 404, `Expected 404 from ${paths[index]}`);
  }
  return ['Both live widget CSP headers restrict framing to same origin', ...paths.slice(2).map(path => `${path} returned 404`)];
}

async function verifyOffOriginFrame(tab, visitorUrl) {
  const widget = new URL(visitorUrl);
  requireStagingOrigin(widget.origin);
  requireSmoke(visitorUrl === `${widget.origin}/hospitals/cedar/widget`, 'Expected the staging Cedar widget URL');
  await tab.playwright.getByRole('heading', { name: 'Unapproved staging iframe parent' }).waitFor({ state: 'visible', timeout: 10000 });
  const frame = tab.playwright.locator('iframe[title="Unapproved Cedar widget"]');
  requireSmoke(await frame.getAttribute('src') === visitorUrl, 'The negative test did not target the live Cedar widget');
  const child = tab.playwright.frameLocator('iframe[title="Unapproved Cedar widget"]');
  requireSmoke(!(await child.getByRole('heading', { name: 'Visitor assistant' }).isVisible()), 'Live widget rendered under an unapproved origin');
  if (await child.getByRole('heading', { name: 'Log in to Vercel' }).isVisible()) {
    return 'Vercel authentication prevented the live off-origin iframe from reaching the widget CSP';
  }
  const logs = await tab.dev.logs({ filter: 'frame-ancestors', limit: 20 });
  requireSmoke(logs.some(log => log.message.includes(new URL(visitorUrl).origin) && /violat|block|refus/i.test(log.message)), 'No browser CSP block was observed for the live Cedar widget');
  return 'Browser blocked the live widget on the unapproved origin';
}
