import { test, expect } from '@playwright/test'

test.describe('E2E: Pending Owner Flow', () => {
  test('Pending owner logs in and sees application under review screen', async ({ page }) => {
    page.on('console', (msg) => console.log('PAGE LOG:', msg.text()))
    page.on('pageerror', (err) => console.log('PAGE ERROR:', err.message))

    // 1. Visit Login page
    await page.goto('/login')

    // 2. Fill credentials for pending owner
    await page.fill('#username', 'owner2')
    await page.fill('#password', 'owner2345')
    await page.click('button[type="submit"]')

    // 3. Lands on /owner
    await page.waitForURL('**/owner**', { timeout: 15000 })
    await page.waitForTimeout(2000)

    console.log('Current URL in pending owner test:', page.url())
    console.log('Page text in pending owner test:', (await page.locator('body').innerText()).slice(0, 300))

    // 4. Verify Application Under Review text is shown
    await expect(page.locator('text=Application Under Review')).toBeVisible({ timeout: 10000 })
  })
})
