// End-to-end smoke test against a running frontend and backend, on a throwaway
// database. Runs on every pull request (.github/workflows/e2e.yml). Locally:
//   CHROME_PATH=/path/to/chrome node e2e/smoke.js
import { createRequire } from 'node:module';
import { chromium } from 'playwright';

// axe-core is installed next to playwright in CI (npm install --no-save).
const AXE = createRequire(import.meta.url).resolve('axe-core/axe.min.js');

const BASE = process.env.E2E_BASE_URL || 'http://localhost:4173';
const API = process.env.E2E_API_URL || 'http://localhost:8765';
const RUN = String(Date.now()).slice(-7);
const failures = [];
let passed = 0;

const check = (name, ok, detail = '') => {
  if (ok) {
    passed += 1;
    console.log(`PASS  ${name}`);
  } else {
    failures.push(name);
    console.log(`FAIL  ${name}${detail ? ` (${detail})` : ''}`);
  }
};

const account = { password: 'password123', country: 'GH', consent_confirmed: true, guardian_email: 'g@test.com' };

const register = async (request, body) => {
  const response = await request.post(`${API}/api/auth/register`, { data: { ...account, ...body } });
  if (!response.ok()) throw new Error(`register failed: ${await response.text()}`);
  return response.json();
};

const signIn = async (page, data) => {
  await page.goto(BASE);
  await page.evaluate((d) => {
    localStorage.setItem('pathwaygh_token', d.token);
    localStorage.setItem('pathwaygh_user', JSON.stringify(d.user));
    localStorage.setItem('pathwaygh_country', d.user.country);
  }, data);
};

// No serious or critical accessibility problems (WCAG 2 A and AA rules).
const axeCheck = async (page, name) => {
  await page.addScriptTag({ path: AXE });
  const found = await page.evaluate(async () => {
    const result = await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } });
    return result.violations
      .filter((v) => v.impact === 'serious' || v.impact === 'critical')
      .map((v) => `${v.id}: ${v.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(', ')}`);
  });
  check(`${name} has no serious accessibility problems`, found.length === 0, found.join(' | ').slice(0, 400));
};

const overflow = (page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {});
const errors = [];

try {
  const desktop = await browser.newContext({ viewport: { width: 1366, height: 900 } });
  const phone = await browser.newContext({ viewport: { width: 390, height: 844 } });

  const jhs = await register(desktop.request, { email: `j${RUN}@test.com`, full_name: 'Ama Mensah', level: 'jhs', grade: 'JHS 3' });
  const shs = await register(phone.request, { email: `s${RUN}@test.com`, full_name: 'Yaw Boateng', level: 'shs', grade: 'SHS 2' });

  // --- Public landing page
  const landing = await desktop.newPage();
  landing.on('pageerror', (e) => errors.push(String(e)));
  await landing.goto(BASE);
  await landing.getByRole('button', { name: 'Start learning' }).waitFor();
  await axeCheck(landing, 'the landing page');
  check('the landing page shows an example pupil', await landing.getByTestId('sample-caption').isVisible());
  await landing.getByText(/Per pupil, per term/).waitFor();
  check('the landing page shows prices from the server', true);

  // --- Drafts never reach the public: the seed has a "(draft)" course.
  const publicCourses = await (await desktop.request.get(`${API}/api/learn/courses`)).json();
  check('a visitor gets no "(draft)" course', publicCourses.length > 0 && !publicCourses.some((c) => /\(draft\)/.test(c.title)), publicCourses.map((c) => c.title).join(', '));

  // --- Landing tags follow /api/public/status. The tutor is off here (Gemini).
  const tutorCard = (page) => page.locator('article', { has: page.getByRole('heading', { name: /Practice with an AI tutor/ }) });
  await landing.getByTestId('country-GH').getByText('Available').waitFor();
  check('with the tutor off, its card says "Coming soon"', (await tutorCard(landing).getByText('Coming soon').count()) === 1);
  check('the hero marks the AI tutor as coming', /checks its own maths\s*Coming soon/.test(await landing.locator('.landing__lede').innerText()));
  check('Nigeria is tagged "Practice questions"', /Practice questions/.test(await landing.getByTestId('country-NG').innerText()));
  check('the landing page says lessons are in English for now', await landing.getByText('Lessons in English for now').isVisible());
  // Its own context: a service worker would answer before the route could.
  const tutorOnContext = await browser.newContext({ viewport: { width: 1366, height: 900 }, serviceWorkers: 'block' });
  const tutorOn = await tutorOnContext.newPage();
  tutorOn.on('pageerror', (e) => errors.push(String(e)));
  await tutorOn.route('**/api/public/status', async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...(await response.json()), tutor_for_pupils: true } });
  });
  await tutorOn.goto(BASE);
  await tutorOn.getByTestId('country-GH').getByText('Available').waitFor();
  check('with the tutor on, its card has no "Coming soon"', (await tutorCard(tutorOn).getByText('Coming soon').count()) === 0);
  check('with the tutor on, the hero has no "Coming soon"', !/Coming soon/.test(await tutorOn.locator('.landing__lede').innerText()));
  await tutorOnContext.close();
  const narrow = await browser.newPage({ viewport: { width: 360, height: 780 } });
  await narrow.goto(BASE);
  await narrow.getByRole('button', { name: 'Start learning' }).waitFor();
  const landingExtra = await overflow(narrow);
  check('the landing page fits a 360px phone', landingExtra <= 0, `${landingExtra}px too wide`);
  await narrow.close();
  check('landing page never mentions certificates', !/certificate/i.test(await landing.locator('body').innerText()));

  // --- Policy pages open for anyone, signed out, straight from their address
  for (const [path, heading] of [['/terms', 'Terms of Service'], ['/refunds', 'Refund Policy'], ['/contact', 'Contact us'], ['/privacy', 'Privacy Policy'], ['/about', 'About Us']]) {
    await landing.goto(`${BASE}${path}`);
    const shown = await landing.getByRole('heading', { level: 1, name: heading }).isVisible().catch(() => false)
      || await landing.getByRole('heading', { level: 1, name: heading }).waitFor({ timeout: 8000 }).then(() => true, () => false);
    check(`${path} opens signed out`, shown);
  }
  await landing.goto(BASE);
  await landing.getByRole('link', { name: 'Refunds' }).click();
  await landing.getByRole('heading', { level: 1, name: 'Refund Policy' }).waitFor();
  check('the landing page links to the refund policy', true);

  // --- A school signs up with its own form and lands on its dashboard
  const school = await desktop.newPage();
  school.on('pageerror', (e) => errors.push(String(e)));
  await school.goto(BASE);
  // No saved country, so the landing page shows, as for a new visitor.
  await school.evaluate(() => localStorage.clear());
  await school.goto(BASE);
  await school.getByRole('button', { name: "I'm a school" }).click();
  await school.getByRole('button', { name: /Ghana/ }).click();
  await school.getByRole('heading', { name: 'Create a school account' }).waitFor();
  check('the school form asks no class or parent questions', !(await school.getByLabel(/class|guardian/i).count()));
  await school.getByLabel('School name').fill(`Demo Academy ${RUN}`);
  await school.getByLabel('Your full name').fill('Kwame Head');
  await school.getByLabel('Your role at the school').selectOption('headteacher');
  await school.getByLabel('Work email').fill(`head${RUN}@schooltest.com`);
  await school.getByLabel('Phone number').fill('024 123 4567');
  await school.getByLabel('Password', { exact: true }).fill('password123');
  await school.getByLabel('Confirm password').fill('password123');
  await school.getByRole('checkbox').check();
  await school.getByRole('button', { name: 'Create school account' }).click();
  await school.waitForURL('**/school-admin');
  await school.getByText(/Join code/).first().waitFor();
  check('a new school lands on its dashboard with a join code', true);
  await axeCheck(school, 'the school dashboard');
  await school.close();

  // --- Desktop menu and Profile
  const page = await desktop.newPage();
  page.on('pageerror', (e) => errors.push(String(e)));
  await signIn(page, jhs);
  await page.goto(`${BASE}/`);
  const nameLink = page.getByRole('link', { name: /Ama Mensah/ }).first();
  await nameLink.waitFor();
  const nav = page.getByRole('navigation', { name: 'Main' });
  const labels = (await nav.getByRole('button').allInnerTexts()).concat(await nav.getByRole('link').allInnerTexts()).map((t) => t.trim()).filter(Boolean);
  check('menu is the learning-only menu', labels.join() === 'Home,Learn,Practice,Flashcards,Progress', labels.join());
  await page.getByText(/Continue where you left off|Your next step|Which class are you in/).first().waitFor();
  await axeCheck(page, 'Home');
  check('Home greets the pupil by name', /good (morning|afternoon|evening), Ama/i.test(await page.locator('.dash-greeting h1').innerText()));
  check('Home has no floating AI tutor button', (await page.locator('.ai-chat-fab').count()) === 0);
  check('Home offers no AI tutor', (await page.getByRole('button', { name: /ai tutor|ask for a hint/i }).count()) === 0);
  await nameLink.click();
  await page.waitForURL('**/profile');
  check('the name in the header opens Profile', true);

  // --- Removed features: old addresses land on Home
  for (const removed of ['/explore', '/explore/school-selection', '/school-choice', '/plan', '/community', '/impact']) {
    await page.goto(`${BASE}${removed}`);
    await page.waitForURL(`${BASE}/`);
    check(`${removed} goes to Home`, new URL(page.url()).pathname === '/');
  }

  // --- Pupils never reach the AI tutor while the provider is Gemini (the
  // default, as here): no hint button, and the API refuses.
  await page.goto(`${BASE}/learn`);
  await page.getByText('JHS Core Mathematics').first().waitFor();
  check('a pupil sees no "(draft)" course', !/\(draft\)/.test(await page.locator('main').innerText()));
  check('a real pupil sees no demo strip', (await page.getByTestId('demo-strip').count()) === 0);
  await page.getByText('JHS Core Mathematics').first().click();
  await page.getByRole('button', { name: /enroll in course/i }).click();
  // Lesson rows only open once the enrolment is saved; clicking before then
  // does nothing, which made this step flaky on a busy runner.
  await page.getByTestId('course-pass-count').waitFor();
  await page.getByText('One', { exact: true }).first().click();
  await page.waitForURL('**/lessons/**');
  await page.getByTestId('start-assignment').waitFor();
  await page.waitForTimeout(1000);
  check('a pupil gets no hint button while the tutor is on Gemini', (await page.getByRole('button', { name: /stuck\? ask for a hint/i }).count()) === 0);
  const tutorApi = await desktop.request.post(`${API}/api/tutor/chat`, { headers: { Authorization: `Bearer ${jhs.token}` }, data: { message: 'How do I start?' } });
  check('the tutor API refuses a pupil while the provider is Gemini', tutorApi.status() === 403 && /tutor isn't switched on yet/.test(await tutorApi.text()), `status ${tutorApi.status()}`);

  // --- Lesson gating: lesson Two opens only after One's assignment is passed
  const jhsAuth = { Authorization: `Bearer ${jhs.token}` };
  const lockedApi = await desktop.request.get(`${API}/api/learn/lessons/jhs-demo-2`, { headers: jhsAuth });
  check('the API refuses a locked lesson', lockedApi.status() === 403, `status ${lockedApi.status()}`);
  await page.goto(`${BASE}/learn/jhs-demo`);
  const rowTwo = page.getByTestId('lesson-row-jhs-demo-2');
  await rowTwo.waitFor();
  await axeCheck(page, 'the course page');
  check('the course page shows lesson Two locked', /Locked/.test(await rowTwo.innerText()));
  check('a locked lesson says why it is locked', /Pass the assignment for One to open this/.test(await rowTwo.innerText()));
  await rowTwo.click();
  await page.waitForTimeout(300);
  check('a locked lesson does not open', !page.url().includes('/lessons/'));
  await page.goto(`${BASE}/learn/jhs-demo/lessons/jhs-demo-2`);
  await page.getByTestId('lesson-locked').waitFor();
  check('opening a locked lesson by its address explains why', true);

  await page.goto(`${BASE}/learn/jhs-demo/lessons/jhs-demo-1`);
  await page.getByRole('button', { name: /mark as read/i }).click();
  await page.getByTestId('start-assignment').click();
  await page.waitForURL('**/assignment');
  await page.getByTestId('begin-assignment').click();
  await page.getByTestId('question-progress').waitFor();
  await axeCheck(page, 'an assignment question');

  // Lesson One's typed-number questions come from a template ("What is
  // 23 + 17?"), with new numbers on every attempt.
  const answerAll = async (right) => {
    const asked = [];
    for (let i = 0; i < 10; i += 1) {
      const progress = await page.getByTestId('question-progress').innerText();
      if (i === 0) check('the assignment shows "Question 1 of 10"', progress.trim() === 'Question 1 of 10', progress);
      const legend = await page.locator('legend').innerText();
      asked.push(legend);
      if (/Pick the word yes/.test(legend)) {
        await page.getByLabel(right ? 'yes' : 'no', { exact: true }).check();
      } else {
        const box = page.getByLabel('Your answer');
        if (i === 0) check('typed answers use a number keyboard', (await box.getAttribute('inputmode')) === 'decimal');
        const [a, b] = legend.match(/(\d+) \+ (\d+)/).slice(1).map(Number);
        await box.fill(right ? String(a + b) : '0');
      }
      if (i < 9) await page.getByTestId('next-question').click();
    }
    await page.getByTestId('hand-in').click();
    await page.getByTestId('assignment-verdict').waitFor();
    return asked;
  };

  const firstPaper = await answerAll(false);
  await axeCheck(page, 'the result (not passed)');
  check('a wrong attempt is "Not passed yet"', /Not passed yet/.test(await page.getByTestId('assignment-verdict').innerText()));
  check('the score shows right answers out of 10', /\/10/.test(await page.getByTestId('assignment-score').innerText()));
  check('Try again waits for the worked solutions', await page.getByTestId('try-again').isDisabled());
  check('the worked solutions are shown', await page.getByText('Add the tens, then the ones', { exact: false }).first().isVisible());
  const firstWrong = page.getByTestId('worked-solutions').locator('.missed .missed__wrong').first();
  check('wrong answers are marked with a cross icon and words', (await firstWrong.locator('svg').count()) === 1 && /You wrote/.test(await firstWrong.innerText()));
  await page.getByTestId('solutions-end').scrollIntoViewIfNeeded();
  await page.waitForFunction(() => !document.querySelector('[data-testid="try-again"]').disabled);
  await page.getByTestId('try-again').click();
  const secondPaper = await answerAll(true);
  const sums = (paper) => paper.filter((q) => /\+/.test(q));
  check('the retry has different numbers', sums(secondPaper).length > 0 && !sums(secondPaper).some((q) => sums(firstPaper).includes(q)), `${sums(firstPaper)[0]} / ${sums(secondPaper)[0]}`);
  check('a right attempt passes and opens lesson 2', /Passed\. Lesson 2 is open/.test(await page.getByTestId('assignment-verdict').innerText()));
  await page.getByTestId('next-lesson').click();
  await page.waitForURL('**/lessons/jhs-demo-2');
  await page.getByRole('heading', { name: 'Two' }).waitFor();
  check('after passing, the next lesson opens', true);
  await axeCheck(page, 'a lesson');

  // --- A video lesson: a poster with a data estimate; the player loads on tap
  await desktop.request.post(`${API}/api/learn/courses/jhs-video-demo/enroll`, { headers: jhsAuth });
  await page.goto(`${BASE}/learn/jhs-video-demo/lessons/jhs-video-demo-1`);
  const play = page.getByTestId('play-video');
  await play.waitFor();
  check('a video lesson says how much data it uses', /uses at least about \d+ MB of data/.test(await page.locator('main').innerText()));
  check('no video player loads before the pupil taps play', (await page.locator('iframe').count()) === 0);
  await play.click();
  await play.waitFor({ state: 'detached' });
  check('tapping play swaps the poster for the player', true);

  // --- Privacy on a shared device: signed-in data must not be stored
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await page.goto(`${BASE}/profile`);
  await page.getByRole('link', { name: /Ama Mensah/ }).first().waitFor();
  await page.waitForTimeout(1500);
  const stored = await page.evaluate(async () => {
    const urls = [];
    for (const name of await caches.keys()) {
      const cache = await caches.open(name);
      urls.push(...(await cache.keys()).map((r) => r.url));
    }
    return urls.filter((url) => new URL(url).pathname.startsWith('/api/'));
  });
  check('no signed-in API response is stored on the device', stored.length === 0, stored.slice(0, 3).join(', '));

  // --- Text-size setting really changes the text
  const sizeOf = () => page.evaluate(() => {
    const el = [...document.querySelectorAll('nav button, nav a')][1];
    return parseFloat(getComputedStyle(el).fontSize);
  });
  const normal = await sizeOf();
  await page.evaluate(() => document.documentElement.setAttribute('data-text-scale', 'larger'));
  const larger = await sizeOf();
  check('the larger text setting scales hard-to-reach text', larger >= normal * 1.2, `${normal}px to ${larger}px`);
  await page.evaluate(() => document.documentElement.setAttribute('data-text-scale', 'normal'));

  // --- Practice labels
  await page.goto(`${BASE}/practice`);
  await page.getByText(/BECE practice questions/).waitFor();
  check('JHS practice says BECE practice questions', true);
  await axeCheck(page, 'Practice');
  await page.goto(`${BASE}/profile`);
  await page.getByText('Ama Mensah').first().waitFor();
  await page.waitForTimeout(500);
  await axeCheck(page, 'Profile');

  // --- Phone
  const mobile = await phone.newPage();
  mobile.on('pageerror', (e) => errors.push(String(e)));
  await signIn(mobile, shs);
  await mobile.goto(`${BASE}/`);
  const phoneProfile = mobile.getByRole('link', { name: /Yaw Boateng/ });
  await phoneProfile.waitFor();
  check('the name is visible at the top on a phone', await phoneProfile.isVisible());
  await phoneProfile.click();
  await mobile.waitForURL('**/profile');
  check('tapping the name on a phone opens Profile', true);

  await mobile.goto(`${BASE}/practice`);
  await mobile.getByText(/WASSCE practice questions/).waitFor();
  check('SHS practice in Ghana says WASSCE practice questions', true);
  const tabs = (await mobile.locator('.mobile-tabbar button').allInnerTexts()).map((text) => text.trim());
  check('phone bar is Home, Learn, Practice, Flashcards, Progress, More', tabs.join() === 'Home,Learn,Practice,Flashcards,Progress,More', tabs.join());
  const tabHeights = await mobile.locator('.mobile-tabbar button').evaluateAll((buttons) => buttons.map((b) => b.getBoundingClientRect().height));
  check('phone tabs are at least 44px tall', tabHeights.every((h) => h >= 44), tabHeights.join());

  const nigeria = await phone.newPage();
  await signIn(nigeria, await register(phone.request, { email: `n${RUN}@test.com`, full_name: 'Tunde Ade', country: 'NG', level: 'shs', grade: 'SHS 1' }));
  await nigeria.goto(`${BASE}/practice`);
  await nigeria.getByText(/SSCE practice questions/).waitFor();
  check('SHS practice in Nigeria says SSCE practice questions', !(await nigeria.locator('body').innerText()).includes('WASSCE practice'));
  await nigeria.close();

  for (const scale of ['normal', 'larger']) {
    for (const route of ['/', '/learn', '/practice', '/flashcards', '/progress', '/profile']) {
      await mobile.goto(`${BASE}${route}`);
      await mobile.evaluate((s) => document.documentElement.setAttribute('data-text-scale', s), scale);
      await mobile.waitForTimeout(600);
      const extra = await overflow(mobile);
      check(`${route} fits a phone at ${scale} text`, extra <= 0, `${extra}px too wide`);
    }
  }

  // --- A school-issued password has to be replaced before anything else
  const head = await register(desktop.request, { email: `h${RUN}@test.com`, full_name: 'Head Teacher', level: 'shs' });
  const auth = { Authorization: `Bearer ${head.token}` };
  await desktop.request.post(`${API}/api/school/create`, { headers: auth, data: { name: 'Demo School', country: 'GH' } });
  await desktop.request.patch(`${API}/api/school/consent`, { headers: auth, data: { attested: true } });
  const issued = await desktop.request.post(`${API}/api/school/students`, { headers: auth, data: { students: [{ full_name: `Esi Addo${RUN}`, grade: 'Primary 3' }] } });
  const pupil = (await issued.json()).students[0];
  const login = await desktop.request.post(`${API}/api/auth/login`, { data: { identifier: pupil.username, password: pupil.temporary_password } });
  const session = await login.json();
  const blocked = await desktop.request.get(`${API}/api/profile/me`, { headers: { Authorization: `Bearer ${session.token}` } });
  check('the server blocks a temporary-password session', blocked.status() === 403, `status ${blocked.status()}`);
  const pupilPage = await desktop.newPage();
  pupilPage.on('pageerror', (e) => errors.push(String(e)));
  await signIn(pupilPage, session);
  await pupilPage.goto(`${BASE}/`);
  await pupilPage.getByRole('heading', { name: /choose your own password/i }).waitFor();
  await pupilPage.getByLabel('Password from your school').fill(pupil.temporary_password);
  await pupilPage.getByLabel('New password', { exact: true }).fill('mynewpass1');
  await pupilPage.getByLabel('New password again').fill('mynewpass1');
  await pupilPage.getByRole('button', { name: /save my password/i }).click();
  await pupilPage.getByRole('heading', { name: /choose your own password/i }).waitFor({ state: 'detached' });
  check('after changing it, the app opens', true);

  // --- The demo school (scripts/seed_demo_school.py): its admin sees the
  // strip on every page, draft courses, and a full Class progress.
  const demoLogin = await desktop.request.post(`${API}/api/auth/login`, { data: { identifier: 'demo.head', password: process.env.DEMO_SCHOOL_PASSWORD || '' } });
  check('the demo admin can sign in', demoLogin.ok(), `status ${demoLogin.status()}`);
  if (demoLogin.ok()) {
    const demoPage = await desktop.newPage();
    demoPage.on('pageerror', (e) => errors.push(String(e)));
    await signIn(demoPage, await demoLogin.json());
    await demoPage.goto(`${BASE}/school-admin`);
    await demoPage.getByTestId('demo-strip').waitFor();
    check('the demo strip says what it is', /Demo school: sample pupils and content, for showing how Learning Hotspot works\./.test(await demoPage.getByTestId('demo-strip').innerText()));
    await demoPage.locator('#cp-class').selectOption('all');
    await demoPage.getByText(/^25 pupils/).waitFor();
    check('the demo admin sees all 25 pupils in Class progress', true);
    check('Class progress shows stuck pupils', (await demoPage.locator('.cp-stuck-row').count()) >= 3);
    check('Class progress shows passed lessons', (await demoPage.locator('.cp-score--passed').count()) > 20);
    await axeCheck(demoPage, 'the demo school dashboard');
    await demoPage.goto(`${BASE}/learn`);
    await demoPage.getByText('JHS 3 Mathematics (draft)').waitFor();
    check('the demo school sees draft courses, with the strip', await demoPage.getByTestId('demo-strip').isVisible());
    await demoPage.close();
  }

  // --- Demo Academy Abuja (issue #116): its admin sees the Nigeria JSS draft
  // courses and the class's activity on JSS Mathematics.
  const abujaLogin = await desktop.request.post(`${API}/api/auth/login`, { data: { identifier: 'demo.abuja.head', password: process.env.DEMO_SCHOOL_PASSWORD || '' } });
  check('the Abuja demo admin can sign in', abujaLogin.ok(), `status ${abujaLogin.status()}`);
  if (abujaLogin.ok()) {
    const abujaPage = await desktop.newPage();
    abujaPage.on('pageerror', (e) => errors.push(String(e)));
    await signIn(abujaPage, await abujaLogin.json());
    await abujaPage.goto(`${BASE}/school-admin`);
    await abujaPage.locator('#cp-class').selectOption('all');
    await abujaPage.getByText(/^10 pupils/).waitFor();
    check('Demo Academy Abuja shows its 10 pupils in Class progress', true);
    check('Abuja Class progress shows passed lessons', (await abujaPage.locator('.cp-score--passed').count()) > 10);
    await abujaPage.goto(`${BASE}/learn`);
    await abujaPage.getByText('JSS Mathematics', { exact: true }).waitFor();
    check('the Abuja demo school sees the Nigeria JSS courses', await abujaPage.getByText('JSS Basic Science', { exact: true }).isVisible());
    await abujaPage.close();
  }

  check('no uncaught page errors', errors.length === 0, errors.join(' | ').slice(0, 300));
} catch (error) {
  failures.push(String(error).slice(0, 500));
  console.log(`CRASH ${String(error).slice(0, 500)}`);
} finally {
  await browser.close();
}

console.log(`\n${passed} passed, ${failures.length} failed`);
process.exit(failures.length ? 1 : 0);
