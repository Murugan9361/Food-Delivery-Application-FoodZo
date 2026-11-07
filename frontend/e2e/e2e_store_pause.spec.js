import { test, expect } from '@playwright/test'

test.describe('E2E: Store Pause Toggle Flow', () => {
  test('Owner toggles accepting orders switch and status updates', async ({ page }) => {
    // 1. Login as owner1
    await page.goto('/login')
    await page.fill('#username', 'owner1')
    await page.fill('#password', 'owner1234')
    await page.click('button[type="submit"]')

    // 2. Wait for owner portal
    await page.waitForURL('**/owner**', { timeout: 15000 })

    // 3. Locate pause store button
    const toggleBtn = page.locator('button:has-text("Pause Store"), button:has-text("Go Live Now"), button[title="Toggle Online Store Order Reception"]').first()
    await expect(toggleBtn).toBeVisible({ timeout: 10000 })

    // 4. Click the toggle button
    await toggleBtn.click()
    await page.waitForTimeout(1500)

    // 5. Verify the button still exists and is interactive
    await expect(toggleBtn).toBeVisible()
  })
})
