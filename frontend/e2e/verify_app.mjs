import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND_DIR = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(FRONTEND_DIR, '..');
const SCREENSHOTS_DIR = path.join(REPO_ROOT, 'docs', 'screenshots');
fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });

const API_PORT = 8011;
const VITE_PORT = 5179;
const API_BASE = `http://127.0.0.1:${API_PORT}`;
const APP_BASE = `http://127.0.0.1:${VITE_PORT}`;
const TMP_DB = path.join(REPO_ROOT, 'data', `e2e_playwright_${Date.now()}.db`);
const TMP_UPLOAD_ROOT = fs.mkdtempSync(path.join(os.tmpdir(), 'salespilot-e2e-'));

function assert(cond, msg) {
  if (!cond) throw new Error(`Assertion failed: ${msg}`);
}

async function waitForUrl(url, timeoutMs = 30000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 300));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

const API_LOG_PATH = path.join(TMP_UPLOAD_ROOT, 'api.log');

function startApi() {
  const py = process.platform === 'win32'
    ? path.join(REPO_ROOT, '.venv', 'Scripts', 'python.exe')
    : path.join(REPO_ROOT, '.venv', 'bin', 'python');
  const logFd = fs.openSync(API_LOG_PATH, 'w');

  return spawn(
    py,
    ['-m', 'uvicorn', 'fastapi_app:app', '--host', '127.0.0.1', '--port', String(API_PORT), '--log-level', 'info'],
    {
      cwd: REPO_ROOT,
      env: {
        ...process.env,
        API_DATABASE_URL: `sqlite:///${TMP_DB.replace(/\\/g, '/')}`,
        AUTH_DEV_BYPASS: 'false',
        UPLOAD_DIR: path.join(TMP_UPLOAD_ROOT, 'uploads'),
        CORS_ORIGINS: `${APP_BASE},http://localhost:${VITE_PORT}`,
        GOOGLE_API_KEY: ' ',
        GROQ_API_KEY: ' ',
        RAG_STORAGE_BACKEND: 'memory',
        MCP_USE_MOCK: 'true',
        LITELLM_LOCAL_MODEL_COST_MAP: 'true',
      },
      stdio: ['ignore', logFd, logFd],
    }
  );
}

function startVite() {
  const cmd = process.platform === 'win32' ? 'npx.cmd' : 'npx';
  return spawn(
    cmd,
    ['vite', '--host', '127.0.0.1', '--port', String(VITE_PORT), '--strictPort'],
    {
      cwd: FRONTEND_DIR,
      env: {
        ...process.env,
        VITE_API_BASE_URL: API_BASE,
      },
      stdio: 'ignore',
      shell: process.platform === 'win32',
    }
  );
}

async function run() {
  let apiProc = startApi();
  const viteProc = startVite();
  let browser;

  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];
  let allowApiFailures = false;

  // Create sample Tata markdown files in OS temp dir
  const tataCaseStudy = path.join(TMP_UPLOAD_ROOT, 'tata_case_study.md');
  const tataImpl = path.join(TMP_UPLOAD_ROOT, 'tata_implementation_guide.md');
  fs.writeFileSync(
    tataCaseStudy,
    '# Tata Enterprise Case Study\n\nTata Motors deployed SalesPilot AI across 50 enterprise seats and reduced manual proposal assembly time by 64%.\n',
    'utf-8'
  );
  fs.writeFileSync(
    tataImpl,
    '# Tata Implementation Guide\n\nPhase 1 CRM integration with SSO and analytics dashboards completed in 4 weeks for Tata regional hubs.\n',
    'utf-8'
  );

  try {
    await waitForUrl(`${API_BASE}/ready`);
    await waitForUrl(APP_BASE);

    browser = await chromium.launch();
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error' && !allowApiFailures) {
        console.error('[browser console.error]', msg.text());
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => {
      console.error('[browser pageerror]', err.message);
      pageErrors.push(err.message);
    });
    page.on('requestfailed', (req) => {
      if (!allowApiFailures) {
        console.error('[browser requestfailed]', req.method(), req.url(), req.failure()?.errorText);
        failedRequests.push(`${req.method()} ${req.url()} (${req.failure()?.errorText})`);
      }
    });
    page.on('response', (res) => {
      if (res.status() >= 400 && !res.url().includes('/auth/refresh') && !allowApiFailures) {
        console.error('[browser http >=400]', res.status(), res.url());
      }
    });

    // (a) Register new admin + verify Greeting & Command Center KPIs & Charts
    await page.goto(`${APP_BASE}/register`, { waitUntil: 'domcontentloaded' });
    await page.locator('#reg-name').fill('Raviraj Kulkarni');
    await page.locator('#reg-org').fill('SalesPilot E2E Org');
    await page.locator('#reg-email').fill('raviraj@salespilot-e2e.test');
    await page.locator('#reg-password').fill('SecurePass123!');
    await page.getByRole('button', { name: 'Create workspace' }).click();

    await page.getByTestId('dashboard-greeting').waitFor({ timeout: 15000 });
    // Clear expected pre-login /auth/refresh 401 probe error on initial mount
    consoleErrors.length = 0;
    const greetingText = await page.getByTestId('dashboard-greeting').textContent();
    assert(greetingText?.includes('Raviraj'), `Expected greeting with Raviraj, got: ${greetingText}`);
    for (const label of ['Open Leads', 'Proposals', 'Pending Approvals', 'Avg Verified ROI']) {
      await page.getByRole('main').getByText(label, { exact: true }).waitFor();
    }
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'command-center.png'), fullPage: true });
    console.log('✓ (a) Auth Registration, Greeting & Command Center verified');

    // (b) Knowledge Base: create Tata folder & upload docs, check chunk viewer
    await page.getByRole('link', { name: 'Knowledge Base' }).click();
    await page.getByRole('heading', { name: 'Knowledge Base', level: 2 }).waitFor();
    await page.locator('input[placeholder*="new company folder"]').fill('Tata');
    await page.locator('input[type="file"][accept*=".md"]').setInputFiles([tataCaseStudy, tataImpl]);
    await page.getByText('tata_case_study.md').waitFor({ timeout: 15000 });
    await page.locator('tbody').getByText('Indexed', { exact: true }).first().waitFor({ timeout: 15000 });
    await page.getByText('case_study.md', { exact: true }).waitFor({ timeout: 10000 });
    console.log('✓ (b) Knowledge Base Tata folder upload & indexing verified');

    // (c) Cmd/Ctrl+K Command Palette search
    await page.getByRole('button', { name: 'Open global search' }).click();
    await page.getByRole('dialog', { name: 'Global Command Search' }).waitFor();
    await page.getByPlaceholder(/Search leads, proposals/i).fill('Meridian');
    await page.getByText('Meridian Financial Group').first().waitFor({ timeout: 10000 });
    await page.keyboard.press('Escape');
    await page.getByRole('dialog', { name: 'Global Command Search' }).waitFor({ state: 'detached' });
    console.log('✓ (c) Global Search (Cmd/Ctrl+K) verified');

    // (d) Workspace: 50-seat Tata proposal + Tabs + Approve -> Proposals 12-slide PPTX
    await page.getByRole('link', { name: 'AI Workspace' }).click();
    await page.getByRole('heading', { name: 'AI Workspace', level: 2 }).waitFor();
    const promptInput = page.locator('textarea').first();
    await promptInput.fill('Prepare a proposal for LEAD-001 for 50 seats using the Tata case study');
    await page.getByRole('button', { name: /Dispatch/i }).click();

    await page.getByText('Generated Proposal').waitFor({ timeout: 30000 });
    await page.getByRole('tab', { name: /Evidence/i }).click();
    await page.getByText(/Tata/i).first().waitFor({ timeout: 10000 });
    await page.getByRole('tab', { name: /Raw JSON/i }).click();
    await page.getByText(/"proposal_id"/).waitFor();
    await page.getByRole('tab', { name: /Summary/i }).click();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'workspace-proposal.png'), fullPage: true });

    // Intelligence routing check
    await promptInput.fill('What competitive advantages do we have for financial sector clients?');
    await page.getByRole('button', { name: /Dispatch/i }).click();
    await page.getByText('intelligence').first().waitFor({ timeout: 30000 });
    console.log('✓ (d) Workspace 50-seat Tata proposal, Result Tabs & Intelligence routing verified');

    // (e) Proposals: Pending approval -> Approve -> 12-slide preview -> Download PPTX -> reload persists
    await page.getByRole('link', { name: 'Proposals' }).click();
    await page.getByRole('button', { name: /Pending approval \(1\)/i }).click();
    await page.locator('tbody tr').first().click();
    await page.getByRole('button', { name: /Approve & Generate PPTX/i }).click();
    await page.getByText(/Proposal approved/i).waitFor({ timeout: 20000 });
    await page.getByText(/Presentation Deck Outline/i).waitFor({ timeout: 10000 });
    await page.getByText(/12 slides/i).waitFor({ timeout: 10000 });

    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: /Download PPTX/i }).click(),
    ]);
    assert(download.suggestedFilename().endsWith('.pptx'), `Expected .pptx download, got ${download.suggestedFilename()}`);

    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.getByText('Approved', { exact: true }).first().waitFor({ timeout: 15000 });
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'proposals-approved.png'), fullPage: true });
    console.log('✓ (e) Proposals approve, 12-slide preview, PPTX download & reload persistence verified');

    // (f) Leads drawer + Esc + Draft proposal deep-link
    await page.getByRole('link', { name: 'Leads' }).click();
    await page.getByRole('heading', { name: /Leads/i, level: 2 }).waitFor({ timeout: 10000 });
    await page.getByText('Meridian Financial Group', { exact: true }).first().waitFor({ timeout: 10000 });
    await page.getByText('Meridian Financial Group', { exact: true }).first().click();
    await page.getByRole('dialog').waitFor();
    await page.getByRole('heading', { name: 'BANT Scorecard' }).waitFor();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, 'leads-drawer.png'), fullPage: true });
    await page.keyboard.press('Escape');
    await page.getByRole('dialog').waitFor({ state: 'detached' });

    await page.getByText('Meridian Financial Group').click();
    await page.getByRole('button', { name: /Draft proposal/i }).click();
    await page.getByRole('heading', { name: 'AI Workspace', level: 2 }).waitFor();
    const prefilled = await page.locator('textarea').first().inputValue();
    assert(prefilled.includes('LEAD-001'), `Expected prefilled prompt with LEAD-001, got: ${prefilled}`);
    console.log('✓ (f) Leads drawer, Esc close, and Draft proposal deep-link verified');

    // (g) Responsive viewports (360, 768, 1280) in dark & light
    for (const theme of ['dark', 'light']) {
      if (theme === 'light') {
        await page.getByRole('button', { name: /Switch to light mode/i }).click();
      }
      for (const width of [360, 768, 1280]) {
        await page.setViewportSize({ width, height: 800 });
        await page.waitForTimeout(100);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth > window.innerWidth
        );
        assert(!overflow, `Horizontal overflow detected at ${width}px (${theme})`);
      }
    }
    console.log('✓ (g) Responsive 360/768/1280 light & dark verified with zero horizontal overflow');

    // (h) Settings & Error state check when API stops
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.getByRole('link', { name: 'Settings' }).click();
    await page.getByText('Account & Team').first().waitFor({ timeout: 10000 }).catch(async () => {
      await page.getByRole('heading', { name: /Settings/i }).first().waitFor();
    });

    allowApiFailures = true;
    apiProc.kill();
    await new Promise((r) => setTimeout(r, 800));
    await page.getByRole('link', { name: 'Proposals' }).click();
    await page.getByRole('alert').first().waitFor({ timeout: 25000 });
    console.log('✓ (h) Settings & offline API error state verified');

    assert(consoleErrors.length === 0, `Console errors: ${consoleErrors.join(' | ')}`);
    assert(pageErrors.length === 0, `Page errors: ${pageErrors.join(' | ')}`);
    assert(failedRequests.length === 0, `Failed requests: ${failedRequests.join(' | ')}`);
    console.log('ALL PLAYWRIGHT CHECKS PASSED');
  } catch (err) {
    if (fs.existsSync(API_LOG_PATH)) {
      const logTail = fs.readFileSync(API_LOG_PATH, 'utf-8').slice(-4000);
      console.error('--- API LOG TAIL ---\n' + logTail + '\n--- END API LOG ---');
    }
    throw err;
  } finally {
    if (browser) await browser.close();
    try { apiProc.kill(); } catch { }
    try { viteProc.kill(); } catch { }
    try { if (fs.existsSync(TMP_DB)) fs.unlinkSync(TMP_DB); } catch { }
    try { fs.rmSync(TMP_UPLOAD_ROOT, { recursive: true, force: true }); } catch {}
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
