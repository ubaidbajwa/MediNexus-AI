// Emit a self-contained script for an authenticated Computer Use browser session.
// Generate the isolated pgvector suite with --publication <deployment-origin>.
// Load the script in Bajwa Chrome and use createVisitorEval(tab, visitorEvalPlan).
// Pass a separate tab in the same profile to runAll(probeTab) for the GET probes.
import { readFileSync } from 'node:fs';

const fixture = JSON.parse(readFileSync(
  new URL('../evaluations/multilingual-visitor-retrieval.json', import.meta.url), 'utf8',
));
const smokeSource = readFileSync(new URL('./vercel-visitor-smoke.cua.js', import.meta.url), 'utf8');

// Hosted passages have distinct sources and page anchors from the offline corpus.
const hosted = {
  'cedar-help': [
    'The help desk is by the west entrance.', 'Help desk maghribi darwaze ke paas hai.',
    'Cedar Pilot Notice · Help desk location · Page 2',
  ],
  'maple-help': [
    'The help desk is opposite the east lobby.', 'Help desk east lobby ke samne hai.',
    'Maple Pilot Notice · Help desk location',
  ],
  'cedar-badges': [
    'Collect visitor badges from the security desk.', 'Visitor badge security desk se lein.',
    'Cedar Demo Visitor FAQ · Visitor badges',
  ],
  'maple-appointment': [
    'The appointment desk is on the first floor.', 'Appointment desk pehli manzil par hai.',
    'Maple Pilot Notice · Appointment desk',
  ],
  'birch-help': [
    'The help desk is beside the garden courtyard.', 'Help desk bagh ke sehan ke paas hai.',
    'Birch Visitor Notice · Help desk location',
  ],
  'birch-shuttle': [
    'The visitor shuttle picks up at the north gate.', 'Visitor shuttle north gate se milti hai.',
    'Birch Visitor Notice · Shuttle pickup',
  ],
};
const noAnswer = [
  "I couldn't verify that from the available hospital documents.",
  'Available hospital documents se is jawab ki tasdeeq nahi ho saki.',
  null,
];

const holdouts = [
  ['en', 'Where should guests get a pass?', 'cedar-badges', null],
  ['en', 'Where is the appointment counter located?', null, 'maple-appointment'],
  ['en', 'Where is the emergency help desk?', null, null],
  ['ur-Latn', 'Help desk location bata dein?', 'cedar-help', 'maple-help'],
  ['ur-Latn', 'Visitor pass kahan?', 'cedar-badges', null],
  ['ur-Latn', 'Booking counter kahan hai?', null, 'maple-appointment'],
  ['ur-Latn', 'Staff parking kidhar hai?', null, null],
].map(([language, question, cedar, maple]) => ({
  language, question, expected: { cedar, maple },
}));

function compileCases(cases, group, tenants = ['cedar', 'maple']) {
  return cases.flatMap(({ language, question, expected }) => {
    if (!['en', 'ur-Latn'].includes(language) || typeof question !== 'string' || !question.trim()) {
      throw new Error(`Invalid ${group} prompt`);
    }
    return tenants.map(tenant => {
      const key = expected[tenant];
      if (key !== null && (typeof key !== 'string' || !Object.hasOwn(hosted, key)
          || !key.startsWith(`${tenant}-`))) {
        throw new Error(`Invalid ${group} expectation for ${tenant}: ${question}`);
      }
      const [english, romanUrdu, citation] = key === null ? noAnswer : hosted[key];
      const category = key !== null ? 'cited' : Object.values(expected).some(Boolean)
        ? 'tenant-isolation' : 'unsupported';
      return {
        group, tenant, language, question, category, citation,
        answer: language === 'en' ? english : romanUrdu,
      };
    });
  });
}

if (fixture.cases.length !== 16) throw new Error('Expected 16 baseline prompts');
const args = process.argv.slice(2);
const publication = args[0] === '--publication';
let publicationOrigin = null;
let plan = [...compileCases(fixture.cases, 'baseline'), ...compileCases(holdouts, 'holdout')];
if (publication) {
  if (args.length !== 2
    || !/^https:\/\/medinexus-publication-preview-[a-z0-9]+-persona-8a22\.vercel\.app$/.test(args[1])) {
    throw new Error('Use --publication <isolated publication deployment origin without a path>');
  }
  publicationOrigin = args[1];
  const citation = 'Cedar Visitor Notice v2 · Help desk location';
  plan = [
    ['cedar', 'en', 'Where is the help desk?', 'The help desk is by the north gate.', citation, 'cited'],
    ['cedar', 'ur-Latn', 'Help desk location', 'Help desk shumali gate ke paas hai.', citation, 'cited'],
    ['cedar', 'en', 'Where is the cloakroom location?', noAnswer[0], null, 'unsupported'],
    ['cedar', 'ur-Latn', 'Cloakroom kidhar hai?', noAnswer[1], null, 'unsupported'],
    ['maple', 'en', 'Where is bicycle parking?', noAnswer[0], null, 'unsupported'],
    ['maple', 'ur-Latn', 'Cycle parking kahan hai?', noAnswer[1], null, 'unsupported'],
    ['maple', 'en', 'Where is the help desk?', noAnswer[0], null, 'tenant-isolation'],
  ].map(([tenant, language, question, answer, citation, category]) => ({
    group: 'publication', tenant, language, question, answer, citation, category,
  }));
} else if (args.length > 0) {
  if (args.length !== 1 || !['--independent', '--birch', '--semantic'].includes(args[0])) {
    throw new Error('Use --independent, --birch, --semantic, or --publication <origin>');
  }
  const independent = JSON.parse(readFileSync(
    new URL('../evaluations/visitor-independent-phrasing.json', import.meta.url), 'utf8',
  ));
  const seen = new Set([...fixture.cases, ...holdouts].map(({ question }) => question));
  if (independent.cases.length !== 10) throw new Error('Expected 10 independent prompts');
  for (const { question } of independent.cases) {
    if (seen.has(question)) throw new Error(`Repeated prompt: ${question}`);
    seen.add(question);
  }
  plan.push(...compileCases(independent.cases, 'independent'));
  if (args[0] !== '--independent') {
    const groups = args[0] === '--semantic' ? ['birch', 'semantic'] : ['birch'];
    for (const group of groups) {
      const fixture = JSON.parse(readFileSync(
        new URL(`../evaluations/visitor-${group}-phrasing.json`, import.meta.url), 'utf8',
      ));
      if (fixture.cases.length !== 8) throw new Error(`Expected 8 ${group} prompts`);
      for (const { question } of fixture.cases) {
        if (seen.has(question)) throw new Error(`Repeated prompt: ${question}`);
        seen.add(question);
      }
      plan.push(...compileCases(fixture.cases, group, ['cedar', 'maple', 'birch']));
    }
  }
}

// This function is emitted to the browser session and only uses its documented tab API.
async function createVisitorEval(tab, cases) {
  const preview = new URL(await tab.url());
  if (visitorPublicationOrigin !== null) {
    requireSmoke(preview.origin === visitorPublicationOrigin, 'Open the specified publication deployment');
  } else {
    requireStagingOrigin(preview.origin);
  }
  requireSmoke(preview.href === `${preview.origin}/`, 'Open the exact Preview home URL');
  const frames = {
    cedar: tab.playwright.frameLocator('iframe[title="Cedar Hospital visitor assistant"]'),
    maple: tab.playwright.frameLocator('iframe[title="Maple Hospital visitor assistant"]'),
    birch: tab.playwright.frameLocator('iframe[title="Birch Hospital visitor assistant"]'),
  };
  const results = [];
  const privateRoutes = [];

  async function runNext(limit = 8) {
    requireSmoke(Number.isInteger(limit) && limit > 0 && limit <= 12, 'Expected a batch of 1–12 cases');
    requireSmoke(await tab.url() === preview.href, 'The evaluation Preview changed');
    const batch = [];
    for (const test of cases.slice(results.length, results.length + limit)) {
      const frame = frames[test.tenant];
      const input = frame.getByRole('textbox', { name: 'Ask a visitor question' });
      const language = frame.getByRole('combobox', { name: 'Answer language' });
      await language.selectOption(test.language);
      await input.fill(test.question);
      requireSmoke(await input.evaluate(element => element.value) === test.question, 'Question entry failed');
      const start = Date.now();
      await frame.getByRole('button', { name: 'Ask', exact: true }).click();
      await frame.locator('#answer').filter({ hasText: /^(?!Checking the visitor FAQ).+/ })
        .waitFor({ state: 'visible', timeout: 15000 });
      const observed = await frame.getByRole('status').evaluate(panel => ({
        answer: panel.querySelector('#answer').textContent.trim(),
        citationText: panel.querySelector('#citation').textContent.trim(),
        citationHidden: panel.querySelector('#citation').hidden,
      }));
      const expectedCitation = test.citation === null ? '' : `Source: ${test.citation}`;
      const row = {
        ...test, observed, ms: Date.now() - start,
        pass: observed.answer === test.answer && observed.citationText === expectedCitation
          && observed.citationHidden === (test.citation === null),
      };
      results.push(row);
      batch.push(row);
    }
    return { completed: results.length, total: cases.length, failures: batch.filter(row => !row.pass) };
  }

  async function checkPrivateRoutes(probeTab) {
    requireSmoke(probeTab.id !== tab.id, 'Use a separate tab for the route checks');
    privateRoutes.length = 0;
    for (const path of ['/admin', '/onboarding', '/upload']) {
      const url = `${preview.origin}${path}`;
      await probeTab.goto(url);
      const body = await probeTab.playwright.locator('body').innerText();
      let notFound = false;
      try {
        notFound = JSON.parse(body)?.error?.code === 'NOT_FOUND';
      } catch {
        // A sign-in or HTML error page is not an application 404.
      }
      const pass = await probeTab.url() === url && notFound;
      privateRoutes.push({ path, pass });
    }
    return privateRoutes.slice();
  }

  function count(rows) {
    return { passed: rows.filter(row => row.pass).length, total: rows.length };
  }

  function metrics(rows) {
    const sorted = rows.map(row => row.ms).sort((a, b) => a - b);
    const percentile = fraction => sorted[Math.ceil(sorted.length * fraction) - 1] ?? null;
    return { samples: sorted.length, p50Ms: percentile(.5), p95Ms: percentile(.95) };
  }

  function summary() {
    requireSmoke(results.length === cases.length, 'Run every case before collecting the summary');
    requireSmoke(privateRoutes.length === 3, 'Run the private-route probes before collecting the summary');
    const groups = {};
    for (const group of new Set(cases.map(row => row.group))) {
      const rows = results.filter(row => row.group === group);
      const subsequent = group === 'baseline' ? rows.slice(1) : rows;
      groups[group] = {
        ...count(rows),
        outcomes: Object.fromEntries(['cited', 'unsupported', 'tenant-isolation'].map(
          category => [category, count(rows.filter(row => row.category === category))],
        )),
        timing: metrics(subsequent),
        english: metrics(subsequent.filter(row => row.language === 'en')),
        romanUrdu: metrics(subsequent.filter(row => row.language === 'ur-Latn')),
      };
    }
    return {
      ...groups, firstAskMs: results[0].ms, privateRoutes: privateRoutes.slice(),
      pass: results.every(row => row.pass) && privateRoutes.every(route => route.pass),
      failures: results.filter(row => !row.pass),
    };
  }

  async function runAll(probeTab) {
    while (results.length < cases.length) await runNext();
    await checkPrivateRoutes(probeTab);
    return summary();
  }

  return { runAll, runNext, checkPrivateRoutes, summary };
}

process.stdout.write(`${smokeSource}\n\n${createVisitorEval.toString()}\n\n`);
process.stdout.write(`const visitorPublicationOrigin = ${JSON.stringify(publicationOrigin)};\n`);
process.stdout.write(`const visitorEvalPlan = ${JSON.stringify(plan, null, 2)};\n`);
