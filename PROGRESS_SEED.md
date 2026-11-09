# Super Admin Unified Dashboard, User Management, Seed Data & Order Lifecycle Audit

**Audit Date:** 2026-11-09  
**Target:** Four-Role System (CUSTOMER, RESTAURANT_OWNER, RIDER, SUPER_ADMIN)

---

## 1. Super Admin Creates All Users
- `POST /api/superadmin/users/` (SUPER_ADMIN only)
  - RESTAURANT_OWNER (user + approved restaurant in 1 transaction): **MISSING** (Need unified endpoint with transactional creation of user + restaurant)
  - RIDER (user + approved rider profile + starting location): **MISSING** (Need unified endpoint)
  - CUSTOMER (user + customer profile + optional default address): **MISSING** (Need unified endpoint)
  - SUPER_ADMIN (created by another superadmin, prevent last superadmin delete/deactivate): **MISSING**
- `GET /api/superadmin/users/` list with filters (role, status, search): **PARTIAL** (Currently separate endpoints `/api/superadmin/customers/`, `/api/superadmin/riders/`, etc.)
- `GET /api/superadmin/users/<id>/` detail: **PARTIAL**
- `PATCH /api/superadmin/users/<id>/` (edit profile): **MISSING**
- `POST /api/superadmin/users/<id>/reset-password/`: **MISSING**
- `POST /api/superadmin/users/<id>/deactivate/` & `/reactivate/`: **PARTIAL** (Rider & restaurant suspend exist; customer block exists; unified user deactivate with reason and AuditLog missing)
- Validation: username unique, password strength, hashed, `must_change_password` flag, audited reasons: **PARTIAL**
- UI "Users" page in Super Admin panel (`/superadmin/users`): **MISSING** (Need Users page with role tabs, Create user drawer with dynamic role form, map pin picker, pasted image preview, password reset, deactivate modal)

---

## 2. Single Super Admin Dashboard (`/superadmin`)
- Unified single-page cockpit at `/superadmin`: **PARTIAL** (Dashboard currently has KPI cards and order stats, but Map, Availability Lists, Live Orders with reassign/cancel, and Sales SVG charts are split into separate subpages `/superadmin/map`, `/superadmin/orders`, etc.)
- Top KPI strip (orders today, revenue, active orders, open restaurants, online riders, available riders, pending approvals, open alerts): **PARTIAL** (Needs available riders & exact matching counters)
- Availability Panel (Restaurants with OPEN/CLOSED/PAUSED/SUSPENDED; Riders with ONLINE-AVAILABLE/ONLINE-BUSY/OFFLINE/STALE/SUSPENDED, distance, masked phone, reveal reason): **PARTIAL**
- Live Map embedded in dashboard (restaurants, rotating/status riders, order routes, nearby riders radius slider 1-10km): **PARTIAL** (LiveMap component exists, needs embedding and radius integration)
- Live Orders table with Reassign rider, Cancel with refund, Details: **PARTIAL** (Exists in `Orders.jsx`, needs single-dashboard integration)
- Sales section (revenue by restaurant, by rider, by day with SVG charts, CSV export): **PARTIAL**
- Auto-refresh 5s with `updated_after` (paused on hidden tab, no overlapping requests): **PARTIAL**
- Unified API `GET /api/superadmin/overview/` (cached 3s, select_related/prefetch_related, no N+1): **MISSING** (Needs new high-performance view)

---

## 3. Data Reset and Seed
- `reset_demo_data --yes`: **PARTIAL** (Existing reset seeds 1 restaurant and 1 rider; needs replacement with the 4 canonical restaurants and 3 riders, plus image URL validation)
- `seed_data` standalone: **PARTIAL** (Has legacy 20-customer seed; needs refactoring to match the exact 4-restaurant, 3-rider, 1-customer specification)
- 4 Restaurants:
  1. Spice Garden (Anna Nagar, South Indian, 13.0850, 80.2101)
  2. Biryani Junction (T. Nagar, Biryani, 13.0418, 80.2341)
  3. Pizza Corner (Adyar, Pizza/Italian, 13.0067, 80.2570)
  4. Wok and Roll (Velachery, Chinese, 12.9755, 80.2207 - out of radius test)
  Status: **PARTIAL**
- 3 Riders:
  1. rider1 (near Spice Garden, 13.0870, 80.2150)
  2. rider2 (near Biryani Junction, 13.0450, 80.2300)
  3. rider3 (far away at Velachery, 12.9800, 80.2200)
  Status: **PARTIAL**
- 1 Customer: demo (Nungambakkam, 13.0569, 80.2425) with default address: **PARTIAL**
- Product catalog in `backend/food/seed/products.json`: **MISSING** (4 categories, 12-14 dishes per restaurant, 52 total with verified image URLs)
- Image URL verification (HEAD/GET with 3s timeout, image/* check): **MISSING**

---

## 4. The Order Flow
- Spice Garden order placement & total calculation: **DONE**
- Out-of-radius rejection for Wok and Roll: **DONE**
- Owner accept with prep time -> Ready: **DONE**
- Auto-dispatch wave nearest first (rider1 before rider3): **DONE**
- 409 conflict on second rider accept: **DONE**
- Rider picked up -> OUT_FOR_DELIVERY -> customer sees 4-digit OTP: **DONE**
- Customer live tracking of rider: **DONE**
- 4-digit cryptographic OTP delivery verification (<150m in GPS mode): **DONE**
- Post-delivery cleanup, payouts, notification, dashboard reflect: **DONE**
- Cancellation reassign & manual admin reassign: **DONE**

---

## 5. Automated Tests (TC494 to TC537 + E2E-A, E2E-B, E2E-C)
- TC494 - TC506 (User Creation by Super Admin): **MISSING**
- TC507 - TC511 (Seed Data & Reset Idempotence): **MISSING**
- TC512 - TC521 (Single Dashboard & Overview API): **MISSING**
- TC522 - TC534 (Order Flow & Reassignment): **MISSING** (Extend existing tests to cover full suite)
- TC535 - TC537 (Permissions & Isolation): **MISSING**
- E2E-A, E2E-B, E2E-C (Playwright Multi-Context): **MISSING**
