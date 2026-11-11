# PROGRESS_RIDER_FEED.md: Audit & Implementation Roadmap

## 1. Audit Summary (Current State)

| Area | Feature | Status | Notes |
|------|---------|--------|-------|
| **Backend Models** | `PlatformSetting.rider_feed_radius_km` | PARTIAL | `PlatformSetting` exists with `default_dispatch_radius_km=5.0`, needs explicit `rider_feed_radius_km` (default 5.0). |
| **Backend Models** | `RiderOrderView` (first_seen_at tracking) | MISSING | Model needed to record which riders saw which orders and when, for super admin visibility audit. |
| **Backend Models** | `RiderOrderSkip` | MISSING | Needed to track skipped orders per rider without affecting other riders. |
| **Backend API** | `GET /api/rider/incoming/` | MISSING | Feed endpoint with `updated_after` ISO filter, 2s cache, 30 req/min throttle, removed list, privacy masking. |
| **Backend API** | `POST /api/rider/incoming/<id>/accept/` | MISSING | Atomic accept with `select_for_update`, 409 for PLACED ("Waiting for the restaurant to accept") and 409 for already taken. |
| **Backend API** | `POST /api/rider/incoming/<id>/skip/` | MISSING | Skips feed card for that rider only, counts toward acceptance rate if an offer was active. |
| **Backend API** | `POST /api/rider/heartbeat/` | PARTIAL | Exists, but needs to return `incoming_count` and `new_since_last` flag for zero-latency audio chime triggers. |
| **Backend Rules** | Block PICKED_UP before READY | PARTIAL | Step validation exists, but must explicitly return 400 "Wait for the restaurant to mark it ready" if order is not `READY`. |
| **Backend Admin** | Visible to N riders on Super Admin | PARTIAL | Super admin order view exists, needs `visible_to_riders` list with `first_seen_at`. |
| **Backend Owner** | Visible to N riders on Owner Live Orders | PARTIAL | Owner orders view exists, needs `visible_riders_count` before pickup. |
| **Frontend UI** | Incoming Orders Section (Rider Dashboard) | MISSING | Cards with stage chip, distances, payout, COD cash, accept/skip, 5s polling with `updated_after`. |
| **Frontend UI** | Audio Chime, Vibration & Notifications | PARTIAL | `RiderChimeManager` exists in `DeliveryDashboard.jsx`, needs hookup to new incoming feed orders. |
| **Frontend UI** | Customer "Finding a delivery partner" | PARTIAL | Stepper exists on tracking page, needs explicit "Finding a delivery partner" stage when waiting for rider. |
| **Automated Tests** | TC826 - TC858 Backend & Frontend | MISSING | Need comprehensive test suite covering all 33 test IDs. |
| **Playwright E2E** | E2E-F1 - E2E-F5 Multi-Context Test | MISSING | Need 4-context Playwright automated browser test suite. |

---

## 2. Implementation Steps

1. **Backend Model Additions & Migrations**:
   - Add `rider_feed_radius_km` to `PlatformSetting`.
   - Add `RiderOrderView` (`order`, `rider`, `first_seen_at`).
   - Add `RiderOrderSkip` (`order`, `rider`, `skipped_at`).
   - Run migrations.
2. **Backend API Endpoints (`rider_views.py`)**:
   - `GET /api/rider/incoming/?updated_after=<ISO>` with eligibility filters (APPROVED, ONLINE_AVAILABLE, fresh GPS <= 60s, within radius, under order limit, under cash limit for COD), privacy masking, 2s caching, and throttling.
   - `POST /api/rider/incoming/<id>/accept/` with 409 checks (PLACED or already taken).
   - `POST /api/rider/incoming/<id>/skip/`.
   - Update `POST /api/rider/heartbeat/` with `incoming_count` and `new_since_last`.
   - Update `POST /api/rider/orders/<id>/picked-up/` to block pickup before `READY`.
   - Super admin & Owner endpoints to return `visible_to_riders` / `visible_riders_count`.
3. **Backend Test Suite (TC826 - TC858)**:
   - Create `backend/food/tests/test_rider_feed.py` implementing all test cases TC826 - TC858.
4. **Frontend Implementation**:
   - Update `DeliveryDashboard.jsx` with Incoming Orders live section, cards, polling, chime, mute toggle, offline & stale GPS warnings.
   - Update `TrackOrder.jsx` for customer "Finding a delivery partner".
   - Update `OwnerLiveOrders` for "N riders can see this order".
   - Update Super Admin order details for "Visible to N riders".
5. **E2E Tests & Verification**:
   - Create `frontend/e2e/rider-feed.spec.js` (E2E-F1 to E2E-F5).
   - Run tests, frontend build, and document results in `TEST_REPORT.md`.
