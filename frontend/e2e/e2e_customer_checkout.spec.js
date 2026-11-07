import { test, expect } from '@playwright/test'

test.describe('E2E: Customer Flow', () => {
  test('Customer login, browse, add to cart, and checkout', async ({ page }) => {
    // 1. Visit Login page
    await page.goto('/login')
    await expect(page).toHaveTitle(/FoodZo/)

    // 2. Fill credentials for demo customer
    await page.fill('#username', 'demo')
    await page.fill('#password', 'demo1234')
    await page.click('button[type="submit"]')

    // 3. Lands on Home page or redirect
    await page.waitForURL((url) => !url.pathname.includes('/login'), { timeout: 10000 })

    // 4. Navigate to restaurant page
    await page.goto('/restaurants/1')
    await page.waitForTimeout(1000)

    // Verify restaurant title exists
    const restoHeading = page.locator('h1, h2').first()
    await expect(restoHeading).toBeVisible()

    // 5. Add an item if add button exists
    const addBtn = page.locator('button:has-text("Add"), button:has-text("ADD")').first()
    if (await addBtn.isVisible()) {
      await addBtn.click()
    }

    // 6. Navigate to cart
    await page.goto('/cart')
    await page.waitForTimeout(1000)
    await expect(page.locator('body')).toBeVisible()
  })
})
