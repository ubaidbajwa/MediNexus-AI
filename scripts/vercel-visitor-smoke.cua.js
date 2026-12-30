// Load this script in a Computer Use browser session, then pass a signed-in
// staging tab from Chrome's Bajwa profile to runVisitorAnswers(tab).
// Use the Vercel connector's authenticated fetch for verifyVisitorHttp.
// See vercel-visitor-frame-probe.mjs for the separate-origin browser check.

const fallback = "I couldn't verify that from the available hospital documents.";
const cedarCitation = 'Cedar Pilot Notice · Help desk location · Page 2';
const mapleCitation = 'Maple Pilot Notice · Help desk location';
const appointmentCitation = 'Maple Pilot Notice · Appointment desk';
const hospitalTestOrigin = 'https://hospital-test.evgroundtruth.com';
const blockedHospitalTestOrigin = 'https://hospital-block-test.evgroundtruth.com';
const hospitalTestWidget = 'https://widget-test.evgroundtruth.com/hospitals/cedar/widget';
const hospitalTestCitation = 'Cedar Visitor Notice v2 · Help desk location';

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

// Pass three tabs from the same signed-in browser profile to
// runProtectedHospitalFrameSmoke. Open the widget top-level first to sign in.
// The checks reload each parent so that results come from this run.
async function verifyProtectedHospitalCitation(widgetTab, parentTab) {
  requireSmoke(await widgetTab.url() === hospitalTestWidget, 'Open the protected widget directly first');
  await widgetTab.playwright.getByRole('heading', { name: 'Visitor assistant' })
    .waitFor({ state: 'visible', timeout: 10000 });
  requireSmoke(await parentTab.url() === `${hospitalTestOrigin}/`, 'Open the approved hospital test page');
  await parentTab.reload();
  requireSmoke(await parentTab.url() === `${hospitalTestOrigin}/`, 'The approved parent redirected during the smoke test');
  const selector = 'iframe[title="Cedar Hospital visitor assistant"]';
  requireSmoke(await parentTab.playwright.locator(selector).getAttribute('src') === hospitalTestWidget,
    'The approved parent must target the protected Cedar widget');
  const frame = parentTab.playwright.frameLocator(selector);
  await frame.getByRole('combobox', { name: 'Answer language' }).selectOption('en');
  const input = frame.getByRole('textbox', { name: 'Ask a visitor question' });
  await input.fill('Where is the help desk?');
  await input.press('Enter');
  await frame.getByText('The help desk is by the north gate.', { exact: true })
    .waitFor({ state: 'visible', timeout: 15000 });
  await frame.getByText(`Source: ${hospitalTestCitation}`, { exact: true })
    .waitFor({ state: 'visible', timeout: 5000 });
  return { parent: hospitalTestOrigin, citation: hospitalTestCitation };
}

async function verifyProtectedHospitalFrameBlock(blockedTab) {
  requireSmoke(await blockedTab.url() === `${blockedHospitalTestOrigin}/`,
    'Open the controlled unapproved hospital test page');
  const navigationStartedAt = Date.now();
  await blockedTab.reload();
  requireSmoke(await blockedTab.url() === `${blockedHospitalTestOrigin}/`,
    'The controlled unapproved parent redirected during the smoke test');
  await blockedTab.playwright.getByRole('heading', { name: 'Cedar Hospital visitor test' })
    .waitFor({ state: 'visible', timeout: 10000 });
  const selector = 'iframe[title="Cedar Hospital visitor assistant"]';
  requireSmoke(await blockedTab.playwright.locator(selector).getAttribute('src') === hospitalTestWidget,
    'The unapproved parent must target the same protected Cedar widget');
  await blockedTab.playwright.waitForLoadState({ state: 'load', timeout: 10000 });
  const child = blockedTab.playwright.frameLocator(selector);
  requireSmoke(!(await child.getByRole('heading', { name: 'Visitor assistant' }).isVisible()),
    'The widget rendered under the unapproved parent');
  requireSmoke(!(await child.getByRole('heading', { name: 'Log in to Vercel' }).isVisible()),
    'Vercel login intercepted the iframe before widget policy could be verified');
  const denial = child.getByText('Widget embedding is not allowed from this origin.', { exact: true });
  if (await denial.isVisible()) {
    return { parent: blockedHospitalTestOrigin, blockedBy: 'widget origin check' };
  }
  const logs = await blockedTab.dev.logs({ filter: 'frame-ancestors', limit: 20 });
  requireSmoke(logs.some(({ message, timestamp }) =>
    Date.parse(timestamp) >= navigationStartedAt
    && message.includes(new URL(hospitalTestWidget).origin)
    && message.includes('frame-ancestors')
    && /violat|block|refus/i.test(message)
    && !/report.only/i.test(message)), 'No widget origin denial or enforced frame-ancestors violation was observed');
  return { parent: blockedHospitalTestOrigin, blockedBy: 'frame-ancestors' };
}

async function runProtectedHospitalFrameSmoke(widgetTab, parentTab, blockedTab) {
  const allowed = await verifyProtectedHospitalCitation(widgetTab, parentTab);
  const blocked = await verifyProtectedHospitalFrameBlock(blockedTab);
  return { allowed, blocked };
}
