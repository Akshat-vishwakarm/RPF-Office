import { expect, test } from '@playwright/test'

test.describe('RPF Duty Manager End-to-End Workflows', () => {
  test('multilingual login, live dashboard, RBAC sidebar, manual roster conflict UI, reports, and mobile drawer', async ({
    page,
  }) => {
    await page.goto('/login')

    // 1. Multilingual switching on Login page (EN -> HI -> MR -> EN)
    await expect(page.getByRole('heading', { name: 'RPF Duty Manager' })).toBeVisible()
    await page.getByTestId('lang-btn-hi').click()
    await expect(page.getByRole('heading', { name: 'आरपीएफ ड्यूटी प्रबंधक' })).toBeVisible()
    await page.getByTestId('lang-btn-mr').click()
    await expect(page.getByRole('heading', { name: 'आरपीएफ कर्तव्य व्यवस्थापक' })).toBeVisible()
    await page.getByTestId('lang-btn-en').click()
    await expect(page.getByRole('heading', { name: 'RPF Duty Manager' })).toBeVisible()

    // 2. Login as Duty Officer (officer_demo)
    await page.locator('#username').fill('officer_demo')
    await page.locator('#password').fill('RpfDemo@2026!')
    await page.getByRole('button', { name: 'Sign In' }).click()

    // 3. Verify live Dashboard loads and Officer sidebar hides User Management & Audit History
    await expect(page.getByRole('heading', { name: 'Administrative Dashboard' })).toBeVisible()
    await expect(page.getByText('Total Sanctioned Staff')).toBeVisible()
    await expect(page.getByRole('link', { name: 'User Management' })).toHaveCount(0)
    await expect(page.getByRole('link', { name: 'Audit History' })).toHaveCount(0)

    // 4. Staff Management & Detail tabs
    await page.getByRole('link', { name: 'Staff Management' }).click()
    await expect(page.getByRole('heading', { name: 'Staff Management' })).toBeVisible()
    await expect(page.getByText('Vikram Kulkarni')).toBeVisible()
    await page.getByRole('link', { name: 'Vikram Kulkarni' }).click()
    await expect(page.getByRole('button', { name: /Duty History/ })).toBeVisible()
    await expect(page.getByText('Restricted (authorized roles only)').first()).toBeVisible()

    // 5. Duty Deployment manual roster editor + conflict detection UI
    await page.getByRole('link', { name: 'Duty Deployment' }).click()
    await expect(page.getByRole('heading', { name: 'Duty Deployment Roster' })).toBeVisible()
    await page.getByRole('link', { name: 'Open Roster' }).first().click()
    await expect(page.getByText(/Manual Allocation Policy/i)).toBeVisible()

    // Click Assign Staff on first open cell and pick staff on approved leave (Sunil Bhoir) -> conflict banner must appear
    await page.getByRole('button', { name: 'Assign Staff' }).first().click()
    await page.getByRole('button', { name: /Select Staff/i }).click()
    await page.getByPlaceholder(/Search staff/i).fill('Sunil Bhoir')
    await page.getByRole('button', { name: /Sunil Bhoir/i }).click()
    await expect(page.getByText('Assignment Conflict Detected')).toBeVisible()
    await page.getByRole('button', { name: 'Cancel' }).click()

    // 6. Reports preview in Hindi
    await page.getByRole('link', { name: 'Reports' }).click()
    await expect(page.getByRole('heading', { name: 'Reports & Official Register Exports' })).toBeVisible()
    await page.getByTestId('lang-btn-hi').click()
    await expect(page.getByRole('heading', { name: 'रिपोर्ट एवं आधिकारिक रजिस्टर निर्यात' })).toBeVisible()
    await page.getByTestId('lang-btn-en').click()
    await expect(page.getByRole('heading', { name: 'Reports & Official Register Exports' })).toBeVisible()

    // 7. Mobile viewport responsiveness check
    await page.setViewportSize({ width: 390, height: 844 })
    await page.getByRole('button', { name: 'Open navigation' }).click()
    await expect(page.getByRole('button', { name: 'Sign Out' })).toBeVisible()
    await page.getByRole('button', { name: 'Sign Out' }).click()

    // 8. Sign in as IPF / Approver -> verify Audit History & contact visibility
    await page.setViewportSize({ width: 1280, height: 800 })
    await page.locator('#username').fill('ipf_demo')
    await page.locator('#password').fill('RpfDemo@2026!')
    await page.getByRole('button', { name: 'Sign In' }).click()
    await expect(page.getByRole('link', { name: 'Audit History' })).toBeVisible()
    await page.getByRole('link', { name: 'Audit History' }).click()
    await expect(page.getByRole('heading', { name: 'Audit History' })).toBeVisible()
    await expect(page.getByText('auth.login_success').first()).toBeVisible()
  })
})
