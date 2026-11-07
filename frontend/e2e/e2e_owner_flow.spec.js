import { test, expect } from '@playwright/test'

test.describe('E2E: Approved Owner Flow', () => {
  test('Approved owner logs in and accesses dashboard, live dispatch board, and menu catalog', async ({ page }) => {
    // 1. Visit Login page
    await page.goto('/login')

    // 2. Fill owner credentials
    await page.fill('#username', 'owner1')
    await page.fill('#password', 'owner1234')
    await page.click('button[type="submit"]')

    // 3. Lands on /owner
    await page.waitForURL('**/owner**', { timeout: 15000 })

    // 4. Verify sidebar navigation elements are rendered
    await expect(page.locator('text=Overview').first()).toBeVisible({ timeout: 10000 })
    await expect(page.locator('text=Live Orders').first()).toBeVisible()
    await expect(page.locator('text=Menu Catalog').first()).toBeVisible()
    await expect(page.locator('text=Coupons & Offers').first()).toBeVisible()

    // 5. Navigate to Menu Catalog
    await page.goto('/owner/menu')
    await page.waitForURL('**/owner/menu**', { timeout: 10000 })
    await expect(page.locator('body')).toBeVisible()

    // 6. Navigate to Live Orders
    await page.goto('/owner/orders')
    await page.waitForURL('**/owner/orders**', { timeout: 10000 })
    await expect(page.locator('body')).toBeVisible()
  })
})
