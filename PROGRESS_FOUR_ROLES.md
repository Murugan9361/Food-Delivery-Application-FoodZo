# Four-Role System Simplification & Verification Report

**Status:** COMPLETE & VERIFIED  
**Date:** 2026-11-07  
**Test Results:**  
- Backend Four Roles & Reset Command (TC451 - TC466): **16/16 PASS**  
- Backend SuperAdmin & Order Lifecycle (TC467 - TC493): **27/27 PASS**  
- Total Backend New Cases: **43/43 PASS**  
- Frontend Vitest Unit/Component Suite: **23/23 PASS**  
- Playwright E2E Suite: **2/2 PASS**  

---

## 1. Four Roles Architecture
The platform has been strictly simplified to exactly four canonical roles:
1. `CUSTOMER`: Public diner ordering food.
2. `RESTAURANT_OWNER`: Restaurant merchant (requires SuperAdmin approval before going live).
3. `RIDER`: Delivery partner fleet (requires SuperAdmin approval before accepting orders).
4. `SUPER_ADMIN`: Internal platform administrator (created strictly via `python manage.py create_superadmin`).

All role registration and access points enforce these four choices:
- `ADMIN` and `SUPER_ADMIN` are rejected with HTTP 400 at public registration.
- Legacy `DELIVERY` role automatically normalizes to `RIDER`.
- Protected routes redirect unauthenticated users to `/login` and role-restricted users to their respective portals (`/superadmin`, `/owner`, `/delivery`, or `/`).

### Canonical Demo Accounts:
| Role | Username | Password | Notes |
|---|---|---|---|
| Super Admin | `superadmin` | `admin1234` | Full platform access, alerts, logs, overrides |
| Restaurant Owner | `owner1` | `owner1234` | Approved owner of *Anjappar Chettinad Restaurant* |
| Rider | `rider1` | `rider1234` | Approved, online rider near restaurant |
| Customer | `demo` | `demo1234` | ₹200.00 FoodZo Cash wallet balance |

---

## 2. Reset Command (`reset_demo_data --yes`)
`python manage.py reset_demo_data --yes`:
- Refuses execution unless `settings.DEBUG is True` and the explicit `--yes` flag is passed.
- Automatically creates a timestamped sqlite backup: `db.backup.<timestamp>.sqlite3`.
- Safely purges non-canonical entities (orders, reviews, alerts, payouts, extra categories, extra users).
- Resets canonical demo accounts and restaurant coordinates (Chennai T. Nagar: `13.0405, 80.2335`).

---

## 3. Product Catalog & Image Security
- Product CRUD endpoints restricted to `RESTAURANT_OWNER` (their own restaurant) and `SUPER_ADMIN` (any restaurant).
- URL-Only image policy: Max 500 characters, protocol must be `http://` or `https://`.
- Explicitly rejects `javascript:`, `data:`, `file:`, `vbscript:`, and `blob:`.
- Deleting a category or product soft-deletes or unlinks items while preserving historic `OrderItem` names and prices.

---

## 4. Nearby Riders & Dispatch Management
- SuperAdmin endpoint `GET /api/superadmin/orders/<id>/nearby-riders/` supports radius (1-10 km) and around (`restaurant`, `customer`, `both`).
- Only returns approved, online riders with fresh heartbeats (<60s) and <3 active orders.
- Rider contact numbers are masked (`******1234`); plain numbers are accessible only with an audited reason.
- Pre-pickup order cancellation by rider reverts order to `READY`, increments `cancellations_count`, logs alerts, and dispatches to remaining nearby riders.

---

## 5. Order Flow & Cryptographic Delivery OTP
- Constant-time 4-digit numeric delivery OTP comparison (`hmac.compare_digest`).
- Locks after 3 invalid attempts with an alert generated for SuperAdmin intervention.
- GPS proximity verification: Delivery must occur within 150m of the delivery location in GPS mode.
- Post-delivery automation: Live coordinates are cleared from the database, rider payout rows are generated, and notifications are sent.
