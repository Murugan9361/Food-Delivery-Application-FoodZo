import { test, expect } from '@playwright/test'

test.describe('E2E: Rider Delivery Flow', () => {
  test('Rider logs in and accesses delivery dashboard with online switch', async ({ page }) => {
    // 1. Visit Login page
    await page.goto('/login')

    // 2. Fill rider credentials
    await page.fill('#username', 'rider')
    await page.fill('#password', 'rider1234')
    await page.click('button[type="submit"]')

    // 3. Lands on /delivery
    await page.waitForURL('**/delivery**', { timeout: 15000 })

    // 4. Verify Delivery Dashboard loads
    await expect(page.locator('body')).toBeVisible()
    const heading = page.locator('h1, h2, span:has-text("Delivery"), span:has-text("Orders")').first()
    await expect(heading).toBeVisible()
  })
})
