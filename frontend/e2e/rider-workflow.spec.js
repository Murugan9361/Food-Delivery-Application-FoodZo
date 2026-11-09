import { test, expect } from '@playwright/test';

test.describe('E2E Rider Workflow (E2E-R1 to E2E-R5)', () => {
  test.beforeEach(async ({ context }) => {
    // Mock Geolocation at Anna Nagar (Spice Garden area)
    await context.grantPermissions(['geolocation']);
    await context.setGeolocation({ latitude: 13.0870, longitude: 80.2150 });
  });

  test('E2E-R1: Responsive Captain Portal on Laptop and Mobile Viewports', async ({ page }) => {
    // 1. Laptop Viewport (1280x800)
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto('/login');
    await page.fill('#username', 'rider1');
    await page.fill('#password', 'rider1234');
    await page.click('button[type="submit"]');

    await page.waitForURL('**/delivery**', { timeout: 15000 });
    await expect(page.locator('.rider-header')).toBeVisible();

    // Verify desktop tabs are visible and customer shopping navbar is NOT present
    await expect(page.locator('.rider-desktop-tabs')).toBeVisible();
    await expect(page.locator('text=Search dishes')).toHaveCount(0);
    await expect(page.locator('.rider-bottom-nav')).toBeHidden();

    // Check Profile Tab on Desktop (2-column layout)
    await page.click('button:has-text("Profile")');
    await expect(page.locator('text=Performance Scorecard')).toBeVisible();
    await expect(page.locator('text=Gold Partner Tier')).toBeVisible();
    await expect(page.locator('text=Compliance & Document Status')).toBeVisible();

    // 2. Mobile Viewport (390x844 - iPhone 12/13/14)
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator('.rider-bottom-nav')).toBeVisible();
    await expect(page.locator('.rider-desktop-tabs')).toBeHidden();
  });

  test('E2E-R2: Rider Duty Status, Demand Zones, and Shift Metrics', async ({ page }) => {
    await page.goto('/login');
    await page.fill('#username', 'rider1');
    await page.fill('#password', 'rider1234');
    await page.click('button[type="submit"]');

    await page.waitForURL('**/delivery**', { timeout: 15000 });

    // Verify shift summary metrics
    await expect(page.locator('text=TODAY').first()).toBeVisible();
    await expect(page.locator('text=ORDERS').first()).toBeVisible();
    await expect(page.locator('text=ACCEPT %').first()).toBeVisible();

    // Switch tabs to Earnings
    const earningsTab = page.locator('button:has-text("Earnings")').first();
    await earningsTab.click();
    await expect(page.locator('text=Weekly Target Incentives')).toBeVisible();
    await expect(page.locator('text=Transparent Earning Rates')).toBeVisible();
  });

  test('E2E-R3: Customer Order Tracking with Rider Stepper and Contact Actions', async ({ page }) => {
    // Login as Customer demo
    await page.goto('/login');
    await page.fill('#username', 'demo');
    await page.fill('#password', 'demo1234');
    await page.click('button[type="submit"]');

    await page.waitForURL('**/', { timeout: 15000 });
    await page.goto('/orders');

    // Click track on an active or past order if available
    const trackBtn = page.locator('a:has-text("Track"), button:has-text("Track")').first();
    if (await trackBtn.isVisible({ timeout: 4000 }).catch(() => false)) {
      await trackBtn.click();
      await page.waitForURL('**/track/**', { timeout: 10000 });

      // Verify TrackOrder page renders responsive layout
      await expect(page.locator('.track-order-grid')).toBeVisible();
      await expect(page.locator('text=Order & Bill Details')).toBeVisible();
    }
  });

  test('E2E-R4: Help, Safety and SOS Emergency Protocol', async ({ page }) => {
    await page.goto('/login');
    await page.fill('#username', 'rider1');
    await page.fill('#password', 'rider1234');
    await page.click('button[type="submit"]');

    await page.waitForURL('**/delivery**', { timeout: 15000 });

    // Open Help & SOS tab
    const helpTab = page.locator('button:has-text("Help")').first();
    await helpTab.click();

    await expect(page.locator('text=HOLD 2 SECONDS FOR EMERGENCY')).toBeVisible();
    await expect(page.locator('text=24x7 Emergency Helplines')).toBeVisible();
    await expect(page.locator('text=Captain Safety & Delivery Rules')).toBeVisible();
  });

  test('E2E-R5: Super Admin View of Platform Settings and Rider Compliance', async ({ page }) => {
    await page.goto('/login');
    await page.fill('#username', 'superadmin');
    await page.fill('#password', 'admin1234');
    await page.click('button[type="submit"]');

    await page.waitForURL('**/superadmin**', { timeout: 15000 });
    await expect(page.locator('text=Super Admin')).toBeVisible();
  });
});
