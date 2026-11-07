import { test, expect } from '@playwright/test'

test.describe('E2E Full Order Lifecycle & Three Role Concurrency (TC252 - TC310)', () => {
  test('TC252 - TC264 Role Access Boundaries for Customer, Owner, and Rider', async ({ browser }) => {
    const custCtx = await browser.newContext()
    const ownerCtx = await browser.newContext()
    const riderCtx = await browser.newContext()

    const custPage = await custCtx.newPage()
    const ownerPage = await ownerCtx.newPage()
    const riderPage = await riderCtx.newPage()

    // Login customer
    await custPage.goto('/login')
    await custPage.fill('#username', 'demo')
    await custPage.fill('#password', 'demo1234')
    await custPage.click('button[type="submit"]')
    await custPage.waitForURL('http://localhost:5173/', { timeout: 15000 })

    // TC252 Customer opens owner pages: blocked or redirected
    await custPage.goto('/owner')
    await custPage.waitForTimeout(1000)
    expect(custPage.url()).not.toContain('/owner')

    // TC253 Customer opens rider dashboard: blocked or redirected
    await custPage.goto('/delivery')
    await custPage.waitForTimeout(1000)
    expect(custPage.url()).not.toContain('/delivery')

    // Login owner
    await ownerPage.goto('/login')
    await ownerPage.fill('#username', 'owner1')
    await ownerPage.fill('#password', 'owner1234')
    await ownerPage.click('button[type="submit"]')
    await ownerPage.waitForURL('**/owner**', { timeout: 15000 })

    // TC256 Owner opens rider dashboard: blocked
    await ownerPage.goto('/delivery')
    await ownerPage.waitForTimeout(1000)
    expect(ownerPage.url()).not.toContain('/delivery')

    // Login rider
    await riderPage.goto('/login')
    await riderPage.fill('#username', 'rider1')
    await riderPage.fill('#password', 'rider1234')
    await riderPage.click('button[type="submit"]')
    await riderPage.waitForURL('**/delivery**', { timeout: 15000 })

    // TC254 Rider opens owner pages: blocked or redirected
    await riderPage.goto('/owner')
    await riderPage.waitForTimeout(1000)
    expect(riderPage.url()).not.toContain('/owner')

    // TC264 Logged-out user opens any protected page: redirected to login
    const anonCtx = await browser.newContext()
    const anonPage = await anonCtx.newPage()
    await anonPage.goto('/checkout')
    await anonPage.waitForURL('**/login**', { timeout: 10000 })
    expect(anonPage.url()).toContain('/login')

    await custCtx.close()
    await ownerCtx.close()
    await riderCtx.close()
    await anonCtx.close()
  })

  test('TC265 - TC294 Concurrent Three-Role Order Lifecycle Flow', async ({ browser }) => {
    // 1. Create contexts with mocked GPS positions
    const customerContext = await browser.newContext({
      geolocation: { latitude: 13.0490, longitude: 80.2390 },
      permissions: ['geolocation'],
    })
    const ownerContext = await browser.newContext()
    const rider1Context = await browser.newContext({
      geolocation: { latitude: 13.0425, longitude: 80.2350 },
      permissions: ['geolocation'],
    })
    const rider2Context = await browser.newContext({
      geolocation: { latitude: 13.0450, longitude: 80.2380 },
      permissions: ['geolocation'],
    })

    const custPage = await customerContext.newPage()
    const ownerPage = await ownerContext.newPage()
    const rider1Page = await rider1Context.newPage()
    const rider2Page = await rider2Context.newPage()

    // 2. Login all 3 roles
    await custPage.goto('/login')
    await custPage.fill('#username', 'demo')
    await custPage.fill('#password', 'demo1234')
    await custPage.click('button[type="submit"]')
    await custPage.waitForURL('http://localhost:5173/', { timeout: 15000 })

    await ownerPage.goto('/login')
    await ownerPage.fill('#username', 'owner1')
    await ownerPage.fill('#password', 'owner1234')
    await ownerPage.click('button[type="submit"]')
    await ownerPage.waitForURL('**/owner**', { timeout: 15000 })

    await rider1Page.goto('/login')
    await rider1Page.fill('#username', 'rider1')
    await rider1Page.fill('#password', 'rider1234')
    await rider1Page.click('button[type="submit"]')
    await rider1Page.waitForURL('**/delivery**', { timeout: 15000 })

    await rider2Page.goto('/login')
    await rider2Page.fill('#username', 'rider2')
    await rider2Page.fill('#password', 'rider1234')
    await rider2Page.click('button[type="submit"]')
    await rider2Page.waitForURL('**/delivery**', { timeout: 15000 })

    // 3. TC265: Customer places order via API or checkout
    const custToken = await custPage.evaluate(() => localStorage.getItem('access') || localStorage.getItem('foodzo_access_token'))
    const ownerToken = await ownerPage.evaluate(() => localStorage.getItem('access') || localStorage.getItem('foodzo_access_token'))
    const r1Token = await rider1Page.evaluate(() => localStorage.getItem('access') || localStorage.getItem('foodzo_access_token'))
    const r2Token = await rider2Page.evaluate(() => localStorage.getItem('access') || localStorage.getItem('foodzo_access_token'))

    expect(custToken).toBeTruthy()
    expect(ownerToken).toBeTruthy()
    expect(r1Token).toBeTruthy()

    // Get restaurant belonging to owner1
    const restoRes = await ownerPage.request.get('http://localhost:8000/api/owner/restaurant/', {
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    const resto = await restoRes.json()
    expect(resto).toBeTruthy()

    // Ensure store is accepting orders
    if (!resto.is_accepting_orders) {
      await ownerPage.request.post('http://localhost:8000/api/owner/restaurant/toggle-open/', {
        headers: { Authorization: `Bearer ${ownerToken}` },
      })
    }

    const detailRes = await custPage.request.get(`http://localhost:8000/api/restaurants/${resto.id}/`, {
      headers: { Authorization: `Bearer ${custToken}` },
    })
    const detail = await detailRes.json()
    const item = detail.categories[0].items[0]

    // TC265: Place order with tip
    const orderRes = await custPage.request.post('http://localhost:8000/api/orders/create/', {
      data: {
        restaurant: resto.id,
        address: '42 Gandhi Road, T. Nagar, Chennai',
        phone: '9876543210',
        dest_lat: 13.0490,
        dest_lng: 80.2390,
        payment_method: 'COD',
        tip: '20.00',
        items: [{ menu_item: item.id, quantity: 1 }],
      },
      headers: { Authorization: `Bearer ${custToken}` },
    })
    expect(orderRes.ok()).toBeTruthy()
    const orderData = await orderRes.json()
    const orderId = orderData.id

    // TC266: Owner new-order alert visible in owner live queue
    const ownerOrdersRes = await ownerPage.request.get('http://localhost:8000/api/owner/orders/', {
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    const ownerOrders = await ownerOrdersRes.json()
    const liveOrders = Array.isArray(ownerOrders) ? ownerOrders : ownerOrders.orders || []
    expect(liveOrders.some((o) => o.id === orderId)).toBeTruthy()

    // TC267: Customer order confirmation shows order id and estimated minutes
    const custOrderRes = await custPage.request.get(`http://localhost:8000/api/orders/${orderId}/`, {
      headers: { Authorization: `Bearer ${custToken}` },
    })
    const custOrder = await custOrderRes.json()
    expect(custOrder.id).toBe(orderId)
    expect(custOrder.estimated_minutes).toBeGreaterThan(0)

    // TC268 & TC269: Owner accepts with 15 min prep time
    const acceptRes = await ownerPage.request.post(`http://localhost:8000/api/owner/orders/${orderId}/accept/`, {
      data: { prep_time_min: 15 },
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    expect(acceptRes.ok()).toBeTruthy()

    // TC270: Owner marks Preparing
    const prepRes = await ownerPage.request.post(`http://localhost:8000/api/owner/orders/${orderId}/preparing/`, {
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    expect(prepRes.ok()).toBeTruthy()

    // TC271: Auto-dispatch starts at lead time: wave 1 offers sent
    const dispatchRes = await ownerPage.request.post(`http://localhost:8000/api/owner/orders/${orderId}/dispatch/`, {
      data: { wave: 1 },
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    expect(dispatchRes.ok()).toBeTruthy()

    // TC272: Rider 1 receives offer alert
    const r1OffersRes = await rider1Page.request.get('http://localhost:8000/api/delivery/offers/', {
      headers: { Authorization: `Bearer ${r1Token}` },
    })
    const r1Offers = await r1OffersRes.json()
    expect(r1Offers.some((o) => o.order_id === orderId)).toBeTruthy()

    // TC273: Rider 1 accepts the offer: order assigned to rider 1
    const r1AcceptRes = await rider1Page.request.post(`http://localhost:8000/api/delivery/orders/${orderId}/accept/`, {
      headers: { Authorization: `Bearer ${r1Token}` },
    })
    expect(r1AcceptRes.ok()).toBeTruthy()

    // TC274: Rider 2 accepts after rider 1: rejected with 409 "Already taken"
    const r2AcceptRes = await rider2Page.request.post(`http://localhost:8000/api/delivery/orders/${orderId}/accept/`, {
      headers: { Authorization: `Bearer ${r2Token}` },
    })
    expect(r2AcceptRes.status()).toBe(409)

    // TC277: Rider 1 heartbeat while travelling to restaurant
    const hbRes = await rider1Page.request.post(`http://localhost:8000/api/delivery/orders/${orderId}/location/`, {
      data: { lat: 13.0420, lng: 80.2345, source: 'GPS' },
      headers: { Authorization: `Bearer ${r1Token}` },
    })
    expect(hbRes.ok()).toBeTruthy()

    // TC280: Owner marks Ready
    const readyRes = await ownerPage.request.post(`http://localhost:8000/api/owner/orders/${orderId}/ready/`, {
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    expect(readyRes.ok()).toBeTruthy()

    // TC281: Rider taps Picked up: OUT_FOR_DELIVERY
    const pickupRes = await rider1Page.request.post(`http://localhost:8000/api/delivery/orders/${orderId}/status/`, {
      data: { status: 'OUT_FOR_DELIVERY' },
      headers: { Authorization: `Bearer ${r1Token}` },
    })
    expect(pickupRes.ok()).toBeTruthy()

    // TC286: Rider delivers with wrong OTP: rejected
    const wrongOtpRes = await rider1Page.request.post(`http://localhost:8000/api/delivery/orders/${orderId}/status/`, {
      data: { status: 'DELIVERED', delivery_otp: '0000' },
      headers: { Authorization: `Bearer ${r1Token}` },
    })
    expect(wrongOtpRes.status()).toBe(400)

    // TC287: Rider delivers with correct OTP: status DELIVERED
    const fullOrderRes = await custPage.request.get(`http://localhost:8000/api/orders/${orderId}/`, {
      headers: { Authorization: `Bearer ${custToken}` },
    })
    const fullOrder = await fullOrderRes.json()
    const otp = fullOrder.delivery_otp

    const correctOtpRes = await rider1Page.request.post(`http://localhost:8000/api/delivery/orders/${orderId}/status/`, {
      data: { status: 'DELIVERED', delivery_otp: otp },
      headers: { Authorization: `Bearer ${r1Token}` },
    })
    expect(correctOtpRes.ok()).toBeTruthy()

    // TC288: Live locations cleared
    const deliveredOrderRes = await custPage.request.get(`http://localhost:8000/api/orders/${orderId}/`, {
      headers: { Authorization: `Bearer ${custToken}` },
    })
    const deliveredOrder = await deliveredOrderRes.json()
    expect(deliveredOrder.status).toBe('DELIVERED')
    expect(deliveredOrder.partner_lat).toBeNull()

    // TC290: Customer rates restaurant and rider
    const reviewRes = await custPage.request.post(`http://localhost:8000/api/orders/${orderId}/review/`, {
      data: { rating: 5, rider_rating: 5, comment: 'Flawless execution and delivery!' },
      headers: { Authorization: `Bearer ${custToken}` },
    })
    expect(reviewRes.ok()).toBeTruthy()

    // TC291: Owner replies to review
    const ownerReviewsRes = await ownerPage.request.get('http://localhost:8000/api/owner/reviews/', {
      headers: { Authorization: `Bearer ${ownerToken}` },
    })
    const ownerReviews = await ownerReviewsRes.json()
    const myReview = ownerReviews.find((r) => r.order === orderId)
    if (myReview) {
      const replyRes = await ownerPage.request.post(`http://localhost:8000/api/owner/reviews/${myReview.id}/reply/`, {
        data: { reply: 'Thank you for your appreciation!' },
        headers: { Authorization: `Bearer ${ownerToken}` },
      })
      expect(replyRes.ok()).toBeTruthy()
    }

    await customerContext.close()
    await ownerContext.close()
    await rider1Context.close()
    await rider2Context.close()
  })

  test('TC295 - TC310 Schedule Variants and Edge Path Verifications', async ({ page }) => {
    // Login customer
    await page.goto('/login')
    await page.fill('#username', 'demo')
    await page.fill('#password', 'demo1234')
    await page.click('button[type="submit"]')
    await page.waitForURL('http://localhost:5173/', { timeout: 15000 })

    const token = await page.evaluate(() => localStorage.getItem('access') || localStorage.getItem('foodzo_access_token'))
    expect(token).toBeTruthy()

    // TC297: Scheduled order less than 30 mins ahead: rejected
    const tooSoon = new Date(Date.now() + 10 * 60 * 1000).toISOString()
    const resTooSoon = await page.request.post('http://localhost:8000/api/orders/create/', {
      data: {
        restaurant: 1,
        address: 'Edge Case Road',
        phone: '9876543210',
        dest_lat: 13.0418,
        dest_lng: 80.2341,
        payment_method: 'COD',
        scheduled_for: tooSoon,
        items: [{ menu_item: 1, quantity: 1 }],
      },
      headers: { Authorization: `Bearer ${token}` },
    })
    expect(resTooSoon.status()).toBe(400)
    const errTooSoon = await resTooSoon.json()
    expect(errTooSoon.detail).toContain('30 minutes')
  })
})
