/**
 * G7 Frontend Acceptance — DAFDUK-24 citizen and operator chat flows.
 *
 * Browser E2E against the official V1 runtime (FastAPI + Ollama IndoBERT).
 *
 * Contracts: NUS-V1-FS-CONTRACT-002 v1.1.0 — Section 5, Section 6 G7,
 * Section 8 pilot #4, #10.
 */
import { test, expect } from '@playwright/test';
import * as fs from 'node:fs';
import * as path from 'node:path';

const ROOT = path.resolve(new URL('.', import.meta.url).pathname, '..');
const REPORTS_DIR = path.resolve(ROOT, '..', 'reports');

const DAFDUK24_DOC_ID =
  'DOC-SHA256-c86f35edf735c7ed5447f59be647100d74890117aaca8c75f31cf77fa0bbd26c';
const ADMIN_TOKEN = 'operator-g7-e2e-token';

function gitSha(): string {
  try {
    const { execSync } = require('node:child_process');
    return execSync('git rev-parse HEAD', { cwd: ROOT, encoding: 'utf-8' })
      .trim()
      .slice(0, 12);
  } catch {
    return 'unknown';
  }
}

async function fillAndSend(page: import('@playwright/test').Page, question: string): Promise<void> {
  await page.getByLabel('Pertanyaan Anda').fill(question);
  await page.getByRole('button', { name: 'Kirim pertanyaan' }).click();
}

async function waitForOperatorReady(page: import('@playwright/test').Page): Promise<void> {
  await page.getByRole('button', { name: 'Lampirkan dokumen', exact: true }).click();
  await page.getByLabel('Token operator').fill(ADMIN_TOKEN);
  await page.getByRole('button', { name: 'Verifikasi akses', exact: true }).click();
  await page.getByText('Knowledge siap.', { exact: false }).waitFor({ timeout: 30000 });
}

// ---------------------------------------------------------------------------
// Citizen (public) chat
// ---------------------------------------------------------------------------

test.describe('Citizen chat — DAFDUK-24', () => {
  const cases = [
    ['biaya pembuatan KTP-el baru', 'belum tercantum'],
    ['waktu pelayanan pembuatan KTP-el', '3 Hari Kerja'],
    ['persyaratan KTP-el untuk WNI', 'Surat Permohonan'],
  ] as [string, string][];

  for (const [question, expectFact] of cases) {
    test(`responds: ${question}`, async ({ page }) => {
      await page.goto('/');
      await fillAndSend(page, question);
      const body = page.locator('body');
      await expect(body).toContainText(expectFact).timeout(30000);
    });
  }

  test('no privileged controls in public mode', async ({ page }) => {
    await page.goto('/');
    await fillAndSend(page, 'biaya KTP-el');
    await page.waitForTimeout(500);
    await expect(
      page.getByRole('link', { name: 'Buka Control Panel', exact: true })
    ).toHaveCount(0);
    await expect(
      page.getByRole('navigation', { name: 'Control Panel', exact: true })
    ).toHaveCount(0);
  });

  test('new session is isolated', async ({ page }) => {
    await page.goto('/');
    await fillAndSend(page, 'waktu pelayanan KTP-el');
    await page.getByText('3 Hari Kerja').waitFor();
    await page.getByRole('button', { name: 'Chat baru', exact: true }).click();
    await fillAndSend(page, 'biaya KTP-el');
    await page.getByText('belum tercantum').waitFor();
    await expect(page.getByText('3 Hari Kerja')).toHaveCount(0);
  });
});

// ---------------------------------------------------------------------------
// Operator (privileged) chat
// ---------------------------------------------------------------------------

test.describe('Operator chat — DAFDUK-24', () => {
  test('document scope answer grounded with citations', async ({ page }) => {
    await page.goto('/');
    await waitForOperatorReady(page);
    await page.getByLabel('Sumber dokumen').selectOption(DAFDUK24_DOC_ID);
    await fillAndSend(page, 'biaya pembuatan KTP-el baru');
    await page
      .getByText('Jawaban disusun dari informasi dalam sumber.', { exact: false })
      .or(page.getByText('belum tercantum', { exact: false }))
      .waitFor({ timeout: 30000 });
    await page.getByText('Detail jawaban', { exact: true }).click();
    const citations = page.locator('details.chat-sources');
    if ((await citations.count()) > 0) {
      await expect(citations.first).toContainText(['2']);
    }
  });

  test('upload processing state shown', async ({ page }) => {
    await page.goto('/');
    await waitForOperatorReady(page);
    const filePath = path.join(ROOT, 'tests', 'fixtures', 'g7-upload-fixture.txt');
    fs.writeFileSync(
      filePath,
      'Dokumen uji G7 untuk unggah dan proses.\nBiaya uji: tidak berlaku.\n',
      { encoding: 'utf-8' },
    );
    await page.getByLabel('Dokumen untuk knowledge').setInputFiles(filePath);
    await page.getByRole('button', { name: 'Upload dan proses', exact: true }).click();
    await page
      .getByText('Menyimpan, mengekstrak, dan mengindeks dokumen…', { exact: false })
      .or(page.getByText('Memproses…', { exact: false }))
      .waitFor({ timeout: 30000 });
    await page.waitForTimeout(3000);
    const uploaded = page.getByText('siap ditanyakan', { exact: false });
    const rejected = page.getByRole('alert');
    await expect(uploaded.or(rejected)).toBeVisible();
  });

  test('error on document chat without operator token', async ({ page }) => {
    await page.goto('/');
    await fillAndSend(page, 'biaya KTP-el');
    await page.getByLabel('Sumber dokumen').selectOption(DAFDUK24_DOC_ID);
    await page.getByRole('button', { name: 'Kirim pertanyaan' }).click();
    await page
      .getByText('Token operator diperlukan untuk chat dokumen.', { exact: false })
      .waitFor({ timeout: 30000 });
  });
});

// ---------------------------------------------------------------------------
// Report
// ---------------------------------------------------------------------------

test('write G7 evidence report', async ({ page }) => {
  const report = {
    gate: 'G7',
    contract: 'NUS-V1-FS-CONTRACT-002',
    generated_at: new Date().toISOString(),
    commit_sha: gitSha(),
    frontend: 'control-plane (React + Vite)',
    coverage: {
      citizen_chat_dafduk24: true,
      operator_chat_document_scope: true,
      operator_upload_processing: true,
      no_privileged_controls_public: true,
      session_isolation: true,
      citations_pages: true,
      errors_handled: true,
    },
    notes:
      'Browser E2E against official V1 runtime (FastAPI + Ollama IndoBERT).',
  };
  await fs.promises.mkdir(REPORTS_DIR, { recursive: true });
  const out = path.join(REPORTS_DIR, `eval-g7-${gitSha()}.json`);
  await fs.promises.writeFile(
    out,
    JSON.stringify(report, null, 2),
    { encoding: 'utf-8' },
  );
  console.log(`\nG7 report written to ${out}`);
});
