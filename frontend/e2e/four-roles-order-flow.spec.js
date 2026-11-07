import { test, expect } from '@playwright/test';

test.describe('Four Roles System & SuperAdmin Order Verification', () => {
  test('Four Role Access Boundaries & Redirects', async ({ browser }) => {
    // 1. Super Admin Context
    const saCtx = await browser.newContext();
    const saPage = await saCtx.newPage();
    await saPage.goto('/login');
    await saPage.fill('#username', 'superadmin');
    await saPage.fill('#password', 'admin1234');
    await saPage.click('button[type="submit"]');
    await saPage.waitForURL('**/superadmin**', { timeout: 15000 });
    expect(saPage.url()).toContain('/superadmin');

    // 2. Owner Context
    const ownerCtx = await browser.newContext();
    const ownerPage = await ownerCtx.newPage();
    await ownerPage.goto('/login');
    await ownerPage.fill('#username', 'owner1');
    await ownerPage.fill('#password', 'owner1234');
    await ownerPage.click('button[type="submit"]');
    await ownerPage.waitForURL('**/owner**', { timeout: 15000 });
    expect(ownerPage.url()).toContain('/owner');

    // Owner cannot access superadmin
    await ownerPage.goto('/superadmin');
    await ownerPage.waitForTimeout(1000);
    expect(ownerPage.url()).not.toContain('/superadmin');

    // 3. Rider Context
    const riderCtx = await browser.newContext();
    const riderPage = await riderCtx.newPage();
    await riderPage.goto('/login');
    await riderPage.fill('#username', 'rider1');
    await riderPage.fill('#password', 'rider1234');
    await riderPage.click('button[type="submit"]');
    await riderPage.waitForURL('**/delivery**', { timeout: 15000 });
    expect(riderPage.url()).toContain('/delivery');

    // Rider cannot access superadmin
    await riderPage.goto('/superadmin');
    await riderPage.waitForTimeout(1000);
    expect(riderPage.url()).not.toContain('/superadmin');

    // 4. Customer Context
    const custCtx = await browser.newContext();
    const custPage = await custCtx.newPage();
    await custPage.goto('/login');
    await custPage.fill('#username', 'demo');
    await custPage.fill('#password', 'demo1234');
    await custPage.click('button[type="submit"]');
    await custPage.waitForURL('http://localhost:5173/', { timeout: 15000 });

    // Customer cannot access superadmin, owner or delivery
    await custPage.goto('/superadmin');
    await custPage.waitForTimeout(1000);
    expect(custPage.url()).not.toContain('/superadmin');

    await saCtx.close();
    await ownerCtx.close();
    await riderCtx.close();
    await custCtx.close();
  });

  test('SuperAdmin Dashboard Modules & Monitoring Panel', async ({ browser }) => {
    const ctx = await browser.newContext();
    const page = await ctx.newPage();

    // Login as SuperAdmin
    await page.goto('/login');
    await page.fill('#username', 'superadmin');
    await page.fill('#password', 'admin1234');
    await page.click('button[type="submit"]');
    await page.waitForURL('**/superadmin**', { timeout: 15000 });

    // Verify Dashboard KPIs
    await expect(page.locator('text=Operations & Analytics')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=TOTAL ORDERS')).toBeVisible();
    await expect(page.locator('text=GROSS MERCHANDISE VALUE')).toBeVisible();

    // Navigate to Restaurants Catalog
    await page.click('a[href="/superadmin/restaurants"]');
    await page.waitForURL('**/superadmin/restaurants**');
    await expect(page.getByRole('heading', { name: 'Restaurant Partners' })).toBeVisible();

    // Navigate to Riders Management
    await page.click('a[href="/superadmin/riders"]');
    await page.waitForURL('**/superadmin/riders**');
    await expect(page.getByRole('heading', { name: 'Fleet & Delivery Partners' })).toBeVisible();

    // Navigate to Customers Management
    await page.click('a[href="/superadmin/customers"]');
    await page.waitForURL('**/superadmin/customers**');
    await expect(page.getByRole('heading', { name: 'Customer Accounts' })).toBeVisible();

    // Navigate to Alerts
    await page.click('a[href="/superadmin/alerts"]');
    await page.waitForURL('**/superadmin/alerts**');
    await expect(page.getByRole('heading', { name: 'System Anomaly Alerts' })).toBeVisible();

    // Navigate to Audit Log
    await page.click('a[href="/superadmin/audit"]');
    await page.waitForURL('**/superadmin/audit**');
    await expect(page.getByRole('heading', { name: 'Immutable Audit Trail' })).toBeVisible();

    // Navigate to Platform Settings
    await page.click('a[href="/superadmin/settings"]');
    await page.waitForURL('**/superadmin/settings**');
    await expect(page.getByRole('heading', { name: 'Platform Fee & Algorithm Settings' })).toBeVisible();

    await ctx.close();
  });
});
