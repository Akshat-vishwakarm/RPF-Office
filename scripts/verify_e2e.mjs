import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium } = require('playwright');

const ARTIFACT_SCRATCH = path.resolve(
  'C:/Users/Akshat/.gemini/antigravity/brain/eff98174-e6e7-49c4-bff5-df8701a7687f/scratch',
);
fs.mkdirSync(ARTIFACT_SCRATCH, { recursive: true });

const BASE_URL = 'http://127.0.0.1:5173';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';

async function waitForReady(url, timeoutMs = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry until timeout
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function run() {
  await waitForReady(`${BASE_URL}/health`);
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ['--no-sandbox'],
  });

  const consoleErrors = [];
  const pageErrors = [];

  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 960 },
      acceptDownloads: true,
    });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => {
      pageErrors.push(err.message);
    });

    // 1. Login Screen
    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '01_login.png'),
      fullPage: true,
    });

    // Click synthetic officer_demo quick-fill button & submit
    await page.getByText('officer_demo').click();
    await page.getByRole('button', { name: 'Sign In' }).click();
    await page.waitForSelector('[data-testid="daily-post-select"]', { timeout: 10000 });

    // 2. Open seeded historical submitted sample sheet (2026-12-21) & capture visual replica screenshot!
    await page.locator('[data-testid="daily-date-input"]').fill('2026-12-21');
    await page.waitForSelector('[data-testid="open-existing-sheet-btn"]', { timeout: 10000 });
    await page.getByTestId('open-existing-sheet-btn').click();
    await page.waitForSelector('[data-testid="register-sheet-table"]', { timeout: 10000 });
    await page.waitForTimeout(400);

    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '02_seeded_register_desktop.png'),
      fullPage: true,
    });

    // 3. Switch language to Hindi & Marathi on the live sheet
    await page.getByTestId('lang-hi').click();
    await page.waitForTimeout(300);
    const hiText = await page.getByTestId('register-sheet-table').innerText();
    assert.ok(hiText.includes('शिफ्ट प्रभारी एवं रोजनामचा'), 'Hindi beat translation visible');
    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '03_register_hindi_desktop.png'),
      fullPage: true,
    });

    await page.getByTestId('lang-mr').click();
    await page.waitForTimeout(300);
    const mrText = await page.getByTestId('register-sheet-table').innerText();
    assert.ok(mrText.includes('शिफ्ट प्रभारी व रोजनामचा'), 'Marathi beat translation visible');

    await page.getByTestId('lang-en').click();
    await page.waitForTimeout(200);

    // 3b. Open new draft sheet for 2026-12-22 to verify Employee Name Detection & Floating History Popup!
    await page.getByRole('link', { name: 'Daily Duty Sheets' }).click();
    await page.waitForSelector('[data-testid="daily-date-input"]', { timeout: 10000 });
    await page.locator('[data-testid="daily-date-input"]').fill('2026-12-22');
    await page.waitForTimeout(400);

    const open22Btn = await page.$('[data-testid="open-existing-sheet-btn"]');
    if (open22Btn) {
      await open22Btn.click();
    } else {
      await page.waitForSelector('[data-testid="create-new-sheet-btn"]', { timeout: 10000 });
      await page.getByTestId('create-new-sheet-btn').click();
    }
    await page.waitForSelector('[data-testid="register-sheet-table"]', { timeout: 10000 });

    // Search "Pan" -> shows Pankaj Ram & Pankaj Kumar -> select Pankaj Ram -> shows 7-day history popup!
    const cctvMorning = page.getByTestId('duty-2-s2');
    await cctvMorning.click();
    await cctvMorning.fill('Pan');
    await page.waitForSelector('[data-testid="staff-suggestions-panel"]', { timeout: 8000 });
    const suggText = await page.getByTestId('staff-suggestions-panel').innerText();
    assert.ok(suggText.includes('Pankaj Ram') && suggText.includes('Pankaj Kumar'), 'Both Pankaj matches displayed');

    await page.getByTestId('staff-suggestions-panel').getByText(/Pankaj Ram/).click();
    await page.waitForSelector('[data-testid="employee-history-popup"]', { timeout: 8000 });
    await page.waitForFunction(
      () =>
        document
          .querySelector('[data-testid="summary-duty-days"]')
          ?.textContent?.trim() === '6',
      { timeout: 8000 },
    );

    // Ensure floating popup does not cover the active cell
    const cellBox = await cctvMorning.boundingBox();
    const popupBox = await page.getByTestId('employee-history-popup').boundingBox();
    assert.ok(cellBox && popupBox, 'Cell and popup bounding boxes exist');
    const overlapsHorizontally =
      popupBox.x < cellBox.x + cellBox.width && popupBox.x + popupBox.width > cellBox.x;
    const overlapsVertically =
      popupBox.y < cellBox.y + cellBox.height && popupBox.y + popupBox.height > cellBox.y;
    assert.ok(!(overlapsHorizontally && overlapsVertically), 'Popup does not cover active cell');

    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '06_pankaj_history_popup.png'),
      fullPage: false,
    });

    // Switch language to Hindi & Marathi while popup stays visible and translated
    await page.getByTestId('lang-hi').click();
    await page.waitForTimeout(250);
    const hiPopupTxt = await page.getByTestId('employee-history-popup').innerText();
    assert.ok(hiPopupTxt.includes('कर्मचारी ड्यूटी इतिहास'), 'Popup translates header to Hindi');
    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '07_history_popup_hindi.png'),
      fullPage: false,
    });

    await page.getByTestId('lang-mr').click();
    await page.waitForTimeout(250);
    const mrPopupTxt = await page.getByTestId('employee-history-popup').innerText();
    assert.ok(mrPopupTxt.includes('कर्मचारी कर्तव्य इतिहास'), 'Popup translates header to Marathi');
    await page.getByTestId('lang-en').click();
    await page.waitForTimeout(200);

    // Escape closes popup; focusing cell reopens it
    await page.keyboard.press('Escape');
    await page.waitForTimeout(200);
    assert.equal(await page.$('[data-testid="employee-history-popup"]'), null, 'Escape closed popup');

    await cctvMorning.click();
    await page.waitForSelector('[data-testid="employee-history-popup"]', { timeout: 6000 });

    // Search "Subh" in another cell & verify match
    const lockupNight = page.getByTestId('duty-3-s1');
    await lockupNight.click();
    await lockupNight.fill('Subh');
    await page.waitForSelector('[data-testid="staff-suggestions-panel"]', { timeout: 6000 });
    assert.ok(
      (await page.getByTestId('staff-suggestions-panel').innerText()).includes('Subh'),
      'Subh suggestion shown',
    );
    await page.keyboard.press('Escape');

    // Employee without history -> Vikas Nair
    const sickName = page.getByTestId('sick-2-name');
    await sickName.click();
    await sickName.fill('Vikas');
    await page.waitForSelector('[data-testid="staff-suggestion-0"]', { timeout: 6000 });
    await page.getByTestId('staff-suggestions-panel').getByText(/Vikas Nair/).click();
    await page.waitForSelector('[data-testid="history-empty-msg"]', { timeout: 6000 });

    // Manual unknown name works without forcing selection
    const leaveName = page.getByTestId('leave-2-name');
    await leaveName.click();
    await leaveName.fill('Manual Guard Test');
    await page.keyboard.press('Escape');

    await page.getByTestId('save-draft-btn').click();
    await page.waitForSelector('[data-testid="editor-banner"]', { timeout: 10000 });

    // 4. Create new Draft Sheet for 2026-12-28 (clean date for E2E test), fill cells, calculate, save & reload!
    await page.getByRole('link', { name: 'Daily Duty Sheets' }).click();
    await page.waitForSelector('[data-testid="daily-date-input"]', { timeout: 10000 });
    await page.locator('[data-testid="daily-date-input"]').fill('2026-12-28');
    await page.waitForTimeout(400);

    const openBtn = await page.$('[data-testid="open-existing-sheet-btn"]');
    if (openBtn) {
      await openBtn.click();
    } else {
      await page.waitForSelector('[data-testid="create-new-sheet-btn"]', { timeout: 10000 });
      await page.getByTestId('create-new-sheet-btn').click();
    }
    await page.waitForSelector('[data-testid="register-sheet-table"]', { timeout: 10000 });

    const sheetUrl = page.url();
    const dutyInput = page.getByTestId('duty-1-s1');
    await dutyInput.fill('ASI E2E Demo\nनियंत्रण कक्ष');
    await page.getByTestId('rest-1-name').fill('CT E2E Rest');
    await page.getByTestId('rest-1-type').fill('CR-01');
    await page.getByTestId('rest-1-fromto').fill('28/12/2026');
    await page.getByTestId('outstation-01').fill('CT Outstation Demo - Aid');

    // Fill Staff Strength & trigger explicit Calculate Totals
    await page.getByTestId('strength-present-ipf').fill('1');
    await page.getByTestId('strength-present-si').fill('1');
    await page.getByTestId('strength-present-asi').fill('4');
    await page.getByTestId('strength-present-hc').fill('10');
    await page.getByTestId('strength-present-ct').fill('24');
    await page.getByTestId('strength-leave-ct').fill('3');
    await page.getByTestId('calculate-totals-btn').click();
    await page.waitForTimeout(400);

    const tpTotal = await page.getByTestId('strength-total_present-total').inputValue();
    assert.equal(tpTotal, '37', 'Total Present calculated as 40 - 3 = 37');

    // Save draft and reload page to verify PostgreSQL persistence
    await page.getByTestId('save-draft-btn').click();
    await page.waitForSelector('[data-testid="editor-banner"]', { timeout: 10000 });
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForSelector('[data-testid="duty-1-s1"]', { timeout: 10000 });

    assert.equal(
      await page.getByTestId('duty-1-s1').inputValue(),
      'ASI E2E Demo\nनियंत्रण कक्ष',
      'Cell value persisted across browser reload',
    );
    assert.equal(
      await page.getByTestId('strength-total_present-total').inputValue(),
      '37',
      'Strength calculation persisted',
    );

    // 5. Submit Sheet -> Verify Download Excel + Download PDF + Past Duty Sheets
    await page.getByTestId('submit-sheet-btn').click();
    await page.waitForSelector('[data-testid="confirm-submit-btn"]', { timeout: 5000 });
    await page.getByTestId('confirm-submit-btn').click();
    await page.waitForFunction(
      () =>
        document
          .querySelector('[data-testid="sheet-status-badge"]')
          ?.textContent?.includes('SUBMITTED') ||
        document
          .querySelector('[data-testid="sheet-status-badge"]')
          ?.textContent?.toUpperCase()
          ?.includes('SUBMITTED'),
      { timeout: 10000 },
    );

    // Verify Excel & PDF download via browser (EN + HI PDF)
    const [excelDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('download-excel-btn').click(),
    ]);
    assert.ok(excelDownload.suggestedFilename().endsWith('.xlsx'), 'Excel filename valid');
    const savedXlsxPath = path.join(ARTIFACT_SCRATCH, excelDownload.suggestedFilename());
    await excelDownload.saveAs(savedXlsxPath);

    const [pdfDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('download-pdf-btn').click(),
    ]);
    assert.ok(pdfDownload.suggestedFilename().endsWith('.pdf'), 'PDF filename valid');
    const savedPdfPath = path.join(ARTIFACT_SCRATCH, pdfDownload.suggestedFilename());
    await pdfDownload.saveAs(savedPdfPath);

    await page.getByTestId('lang-hi').click();
    await page.waitForTimeout(200);
    const [pdfHiDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByTestId('download-pdf-btn').click(),
    ]);
    const savedHiPdfPath = path.join(ARTIFACT_SCRATCH, 'hindi_' + pdfHiDownload.suggestedFilename());
    await pdfHiDownload.saveAs(savedHiPdfPath);
    await page.getByTestId('lang-en').click();
    await page.waitForTimeout(200);

    // Navigate to Past Duty Sheets
    await page.getByRole('link', { name: 'Past Duty Sheets' }).click();
    await page.waitForSelector('tbody tr td button', { timeout: 10000 });
    await page.waitForTimeout(250);
    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '04_past_sheets.png'),
      fullPage: true,
    });

    // 6. Test mobile viewport horizontal scroll behavior on the register
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(sheetUrl, { waitUntil: 'networkidle' });
    await page.waitForSelector('[data-testid="register-sheet-table"]', { timeout: 10000 });
    await page.screenshot({
      path: path.join(ARTIFACT_SCRATCH, '05_mobile_register.png'),
      fullPage: false,
    });

    assert.equal(consoleErrors.length, 0, `Console errors found: ${consoleErrors.join('; ')}`);
    assert.equal(pageErrors.length, 0, `Page errors found: ${pageErrors.join('; ')}`);

    console.log(
      JSON.stringify({
        ok: true,
        sheetUrl,
        excelFile: savedXlsxPath,
        pdfFile: savedPdfPath,
        hindiPdfFile: savedHiPdfPath,
        screenshotsDir: ARTIFACT_SCRATCH,
      }),
    );
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
