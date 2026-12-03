// End-to-end smoke test against a running frontend and backend, on a throwaway
// database. Runs on every pull request (.github/workflows/e2e.yml). Locally:
//   CHROME_PATH=/path/to/chrome node e2e/smoke.js
import { chromium } from 'playwright';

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
  await landing.getByRole('button', { name: /get started/i }).first().waitFor();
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
  check('the landing page links to the Refund Policy', true);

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
  await school.getByText(/Join code/).waitFor();
  check('a new school lands on its dashboard with a join code', true);
  await school.close();

  // --- Desktop menu and Profile
  const page = await desktop.newPage();
  page.on('pageerror', (e) => errors.push(String(e)));
  await signIn(page, jhs);
  await page.goto(`${BASE}/`);
  const nameLink = page.getByRole('link', { name: /Ama Mensah/ }).first();
  await nameLink.waitFor();
  const nav = page.locator('nav').first();
  const labels = (await nav.getByRole('button').allInnerTexts()).concat(await nav.getByRole('link').allInnerTexts()).map((t) => t.trim()).filter(Boolean);
  check('menu is the learning-only menu', labels.join() === 'Home,Learn,Practice,Flashcards,Progress', labels.join());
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

  // --- The AI tutor opens from a lesson, and waits for consent
  await page.goto(`${BASE}/learn`);
  await page.getByText('JHS Core Mathematics').first().click();
  await page.getByRole('button', { name: /enroll in course/i }).click();
  await page.getByText('One', { exact: true }).first().click();
  await page.waitForURL('**/lessons/**');
  await page.getByRole('button', { name: /stuck\? ask for a hint/i }).click();
  const tutor = page.getByRole('dialog', { name: 'AI tutor' });
  await tutor.getByRole('note').waitFor();
  check('the tutor panel always says it is an AI helper', /AI helper/.test(await tutor.getByRole('note').innerText()));
  await tutor.getByRole('status').waitFor();
  check('the tutor waits for consent with a plain message', /parent or guardian agrees/.test(await tutor.getByRole('status').innerText()));
  await tutor.getByRole('button', { name: 'Close AI tutor' }).click();

  // --- Lesson gating: lesson Two opens only after One's assignment is passed
  const jhsAuth = { Authorization: `Bearer ${jhs.token}` };
  const lockedApi = await desktop.request.get(`${API}/api/learn/lessons/jhs-demo-2`, { headers: jhsAuth });
  check('the API refuses a locked lesson', lockedApi.status() === 403, `status ${lockedApi.status()}`);
  await page.goto(`${BASE}/learn/jhs-demo`);
  const rowTwo = page.getByTestId('lesson-row-jhs-demo-2');
  await rowTwo.waitFor();
  check('the course page shows lesson Two locked', /Locked/.test(await rowTwo.innerText()) && /Pass the assignment for One to open this/.test(await rowTwo.innerText()));
  await rowTwo.click();
  await page.waitForTimeout(500);
  check('a locked lesson does not open', !page.url().includes('/lessons/'));
  await page.goto(`${BASE}/learn/jhs-demo/lessons/jhs-demo-2`);
  await page.getByTestId('lesson-locked').waitFor();
  check('opening a locked lesson by its address explains why', true);

  await page.goto(`${BASE}/learn/jhs-demo/lessons/jhs-demo-1`);
  await page.getByRole('button', { name: /mark as read/i }).click();
  await page.getByTestId('start-assignment').click();
  await page.waitForURL('**/assignment');
  await page.getByTestId('begin-assignment').click();

  const answerAll = async (right) => {
    for (let i = 0; i < 10; i += 1) {
      const progress = await page.getByTestId('question-progress').innerText();
      if (i === 0) check('the assignment shows "Question 1 of 10"', progress.trim() === 'Question 1 of 10', progress);
      const legend = await page.locator('legend').innerText();
      if (/Pick the word yes/.test(legend)) {
        await page.getByLabel(right ? 'yes' : 'no', { exact: true }).check();
      } else {
        const box = page.getByLabel('Your answer');
        if (i === 0) check('typed answers use a number keyboard', (await box.getAttribute('inputmode')) === 'decimal');
        await box.fill(right ? legend.match(/\d+/)[0] : '0');
      }
      if (i < 9) await page.getByTestId('next-question').click();
    }
    await page.getByTestId('hand-in').click();
    await page.getByTestId('assignment-verdict').waitFor();
  };

  await answerAll(false);
  check('a wrong attempt fails', /Not yet/.test(await page.getByTestId('assignment-verdict').innerText()));
  check('Try again waits for the worked solutions', await page.getByTestId('try-again').isDisabled());
  await page.getByTestId('worked-solutions').locator('summary').click();
  check('the worked solutions are shown', await page.getByText('The answer is 1.', { exact: false }).first().isVisible());
  await page.waitForFunction(() => !document.querySelector('[data-testid="try-again"]').disabled);
  await page.getByTestId('try-again').click();
  await answerAll(true);
  check('a right attempt passes', /You passed/.test(await page.getByTestId('assignment-verdict').innerText()));
  await page.getByTestId('next-lesson').click();
  await page.waitForURL('**/lessons/jhs-demo-2');
  await page.getByRole('heading', { name: 'Two' }).waitFor();
  check('after passing, the next lesson opens', true);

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

  check('no uncaught page errors', errors.length === 0, errors.join(' | ').slice(0, 300));
} catch (error) {
  failures.push(String(error).slice(0, 500));
  console.log(`CRASH ${String(error).slice(0, 500)}`);
} finally {
  await browser.close();
}

console.log(`\n${passed} passed, ${failures.length} failed`);
process.exit(failures.length ? 1 : 0);
