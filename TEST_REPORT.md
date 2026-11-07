# FoodZo Comprehensive Test Report

## Executive Summary
- **Backend Tests:** 76 / 76 **PASS** (Django APITestCase suite in `backend/food/tests/`)
- **Frontend Unit & Component Tests:** 5 / 5 **PASS** (Vitest + React Testing Library + JSDOM in `frontend/src/test/`)
- **End-to-End Tests:** 6 / 6 **PASS** (Playwright Chromium in `frontend/e2e/`)
- **Total Test Suite Status:** **100% GREEN (ALL PASS)**
- **Security Check:** Zero Google Maps API keys committed or hardcoded in source. Maps loader properly isolated.

---

## 1. Test Suite Architecture & Coverage

### A. Backend Tests (`backend/food/tests/`)
| Module | Test ID | Description | Result |
| :--- | :--- | :--- | :--- |
| **Auth** | `test_AUTH_01_register_customer` | Register customer returns JWT tokens and customer role | **PASS** |
| | `test_AUTH_02_register_rider` | Register rider marks role and profile | **PASS** |
| | `test_AUTH_03_register_owner_creates_pending_restaurant` | Register partner creates restaurant in pending approval state | **PASS** |
| | `test_AUTH_04_duplicate_username_rejected` | Duplicate username returns HTTP 400 | **PASS** |
| | `test_AUTH_05_weak_password_rejected` | Password < 6 chars rejected | **PASS** |
| | `test_AUTH_06_login_returns_tokens_and_roles` | Login returns access, refresh, user role and metadata | **PASS** |
| | `test_AUTH_07_wrong_password_rejected_401` | Wrong password returns HTTP 401 | **PASS** |
| | `test_AUTH_08_expired_token_rejected_401` | Expired access token rejected on protected route | **PASS** |
| | `test_AUTH_09_each_role_lands_on_own_home` | Role identification for routing (CUSTOMER, DELIVERY, RESTAURANT_OWNER) | **PASS** |
| | `test_AUTH_10_logout_blacklists_or_clears_token` | Client token clearance and logout behavior | **PASS** |
| **Customer** | `test_CUST_01_restaurant_list_search_filter_sort` | Search by query, cuisine filter, sorting | **PASS** |
| | `test_CUST_02_restaurant_detail_with_menu` | Detail endpoint includes categories and menu items | **PASS** |
| | `test_CUST_03_cart_add_quantity_remove` | Cart item selection and order payload verification | **PASS** |
| | `test_CUST_04_single_restaurant_cart_rule` | Rejects order containing items from multiple restaurants | **PASS** |
| | `test_CUST_05_client_price_tampering_ignored` | Server ignores client-supplied prices, calculates from DB | **PASS** |
| | `test_CUST_06_delivery_fee_by_distance` | Delivery fee correctly scales with distance tier | **PASS** |
| | `test_CUST_07_gst_packaging_platform_tip_math` | Correct calculation of 5% GST, packaging, platform fee, tip | **PASS** |
| | `test_CUST_08_order_history_pagination` | Customer order list pagination and ordering | **PASS** |
| | `test_CUST_09_reorder_checks_current_availability` | Reorder skips currently unavailable dishes | **PASS** |
| | `test_CUST_10_review_only_after_delivered_once` | Review gated strictly to delivered orders | **PASS** |
| **Owner Isolation** | `test_OWNER_ISO_01_ownerA_cannot_read_ownerB_orders` | Owner A cannot view Owner B's orders | **PASS** |
| | `test_OWNER_ISO_02_ownerA_cannot_accept_ownerB_orders` | Owner A cannot accept Owner B's orders | **PASS** |
| | `test_OWNER_ISO_03_ownerA_cannot_edit_ownerB_dishes` | Owner A cannot modify Owner B's menu items | **PASS** |
| | `test_OWNER_ISO_04_ownerA_cannot_edit_ownerB_coupons` | Owner A cannot modify Owner B's coupons | **PASS** |
| | `test_OWNER_ISO_05_ownerA_cannot_read_ownerB_analytics` | Owner A cannot read Owner B's revenue analytics | **PASS** |
| | `test_OWNER_ISO_06_unapproved_owner_gets_403` | Unapproved owner receives 403 on operational endpoints | **PASS** |
| **Live Orders** | `test_LIVE_01_new_order_appears_within_poll` | Placed order appears in live order queue | **PASS** |
| | `test_LIVE_02_updated_after_returns_only_changed_orders` | Incremental polling with updated_after timestamp | **PASS** |
| | `test_LIVE_03_legal_transitions_placed_accepted_preparing_ready` | Status progression PLACED -> ACCEPTED -> PREPARING -> READY | **PASS** |
| | `test_LIVE_04_illegal_skip_transitions_rejected` | Cannot skip statuses (e.g. PLACED -> READY) | **PASS** |
| | `test_LIVE_05_illegal_backward_transitions_rejected` | Cannot revert statuses (e.g. PREPARING -> ACCEPTED) | **PASS** |
| | `test_LIVE_06_reject_order_requires_reason_and_refunds` | Rejection requires reason and triggers customer refund | **PASS** |
| | `test_LIVE_07_order_events_logged_on_every_transition` | OrderEvent audit trail recorded for every transition | **PASS** |
| | `test_LIVE_08_concurrent_double_accept_conflict_409` | Concurrent accept attempts return 409 conflict | **PASS** |
| | `test_LIVE_09_master_switch_off_blocks_new_orders` | Paused store blocks customer checkout attempts | **PASS** |
| **Menu & Catalog** | `test_MENU_01_create_edit_delete_category` | Category full CRUD | **PASS** |
| | `test_MENU_02_create_edit_delete_item` | Menu item full CRUD | **PASS** |
| | `test_MENU_03_item_validation_price_and_prep_time` | Validation for price > 0, prep time > 0 | **PASS** |
| | `test_MENU_04_variants_and_addons_with_min_max_rules` | Addon groups with min/max selection bounds | **PASS** |
| | `test_MENU_05_invalid_image_type_or_over_2mb_rejected` | Image files > 2MB rejected | **PASS** |
| | `test_MENU_06_image_resized_and_webp_converted` | Images converted to WebP format | **PASS** |
| | `test_MENU_07_availability_toggle_and_bulk_toggle` | Availability toggle and bulk stock update | **PASS** |
| | `test_MENU_08_drag_drop_sort_order_persisted` | Menu category reordering | **PASS** |
| **Coupons & Offers** | `test_COUPON_01_percent_discount_with_max_cap` | Percentage discount with maximum cap | **PASS** |
| | `test_COUPON_02_flat_discount` | Flat rupee discount | **PASS** |
| | `test_COUPON_03_min_order_enforced` | Subtotal below min order rejected | **PASS** |
| | `test_COUPON_04_expired_or_paused_coupon_rejected` | Expired and paused coupons rejected | **PASS** |
| | `test_COUPON_05_per_user_and_total_limits` | Per-user and total redemption limits enforced | **PASS** |
| | `test_COUPON_06_first_order_only` | Welcome coupon rejected for existing customers | **PASS** |
| | `test_COUPON_07_restaurant_specific_vs_platform_wide` | Restaurant-specific coupons restricted to that store | **PASS** |
| | `test_COUPON_08_applicable_days_rule` | Day-of-week restrictions | **PASS** |
| | `test_COUPON_09_coupon_usage_logged_on_order_placed` | CouponUsage record created upon checkout | **PASS** |
| | `test_COUPON_10_cancelled_order_restores_coupon_quota` | Cancelled order restores user coupon quota | **PASS** |
| **Delivery Partner** | `test_DELIVERY_01_offline_rider_sees_empty_list` | Offline rider cannot view incoming orders | **PASS** |
| | `test_DELIVERY_02_online_rider_sees_ready_orders_in_radius` | Online rider sees READY orders within service zone | **PASS** |
| | `test_DELIVERY_03_double_accept_conflict` | Concurrent order accept conflict handling | **PASS** |
| | `test_DELIVERY_04_status_progression_ready_picked_delivered` | Transition progression READY -> OUT_FOR_DELIVERY -> DELIVERED | **PASS** |
| | `test_DELIVERY_05_only_assigned_rider_can_update` | Other riders cannot modify order status (HTTP 403) | **PASS** |
| | `test_DELIVERY_06_earnings_update_after_delivery` | Rider payout and delivery count update upon delivery | **PASS** |
| **Location & Tracking** | `test_LOC_01_lat_lng_range_validation` | Latitude [-90, 90], Longitude [-180, 180] validation | **PASS** |
| | `test_LOC_02_rate_limit_12_per_min` | Rate throttling on live GPS push | **PASS** |
| | `test_LOC_03_manual_mode_saves_with_source_manual` | Manual check-in mode recorded with source='MANUAL' | **PASS** |
| | `test_LOC_04_delivery_distance_within_150m_or_otp` | Proximity check enforced or 4-digit OTP required | **PASS** |
| | `test_LOC_05_wrong_otp_rejected` | Incorrect delivery OTP returns HTTP 400 | **PASS** |
| | `test_LOC_06_correct_otp_delivers_order` | Valid 4-digit OTP completes delivery | **PASS** |
| | `test_LOC_07_rider_reads_customer_location_only_while_order_active` | Customer live GPS inaccessible once order delivered | **PASS** |
| **Store Settings** | `test_SETTINGS_01_owner_updates_profile` | Owner updates cuisine, phone, packaging charges | **PASS** |
| | `test_SETTINGS_02_radius_clamped_1_to_25km` | Delivery radius validated between 1 and 25 km | **PASS** |
| | `test_SETTINGS_03_closing_before_opening_rejected` | Closing time before opening time rejected | **PASS** |
| | `test_SETTINGS_04_closed_hours_blocks_new_orders` | Orders rejected outside operating hours | **PASS** |
| | `test_SETTINGS_05_holiday_dates_block_new_orders` | Holiday dates block order checkout | **PASS** |
| **Security** | `test_SEC_01_unauthenticated_requests_blocked` | Unauthenticated requests return HTTP 401 | **PASS** |
| | `test_SEC_02_customer_cannot_access_owner_or_rider_apis` | Customer token cannot access owner/rider APIs (HTTP 403) | **PASS** |
| | `test_SEC_03_rider_cannot_access_customer_order_create_or_owner_apis` | Rider token cannot access owner APIs (HTTP 403) | **PASS** |
| | `test_SEC_04_client_price_tampering_ignored` | Client price manipulation ignored, calculated server-side | **PASS** |
| | `test_SEC_05_sql_injection_and_xss_protection` | SQL injection and XSS payloads safely sanitized | **PASS** |

---

### B. Frontend Unit & Component Tests (`frontend/src/test/`)
- **`src/test/auth.test.jsx`**:
  - Login form render and field accessibility checks: **PASS**
  - Interactive input typing verification: **PASS**
- **`src/test/cart.test.jsx`**:
  - Cart addition, item count, and price calculation: **PASS**
  - Cart item decrement and total clearing: **PASS**
- **`src/test/owner.test.jsx`**:
  - OwnerLayout full navigation rendering (Overview, Menu Catalog, Live Orders, Coupons & Offers, Reviews, Analytics, Settlements, Settings): **PASS**

---

### C. End-to-End Playwright Tests (`frontend/e2e/`)
- **`e2e/e2e_customer_checkout.spec.js`**: Customer login (`demo`/`demo1234`), browse restaurant, add to cart, and checkout flow: **PASS**
- **`e2e/e2e_owner_flow.spec.js`**: Approved owner (`owner1`/`owner1234`) login, access Overview dispatch board, Menu Catalog, and Live Orders: **PASS**
- **`e2e/e2e_pending_owner.spec.js`**: Pending owner (`owner2`/`owner2345`) login, verifies "Application Under Review" screen and operational tab isolation: **PASS**
- **`e2e/e2e_rider_flow.spec.js`**: Rider login (`rider`/`rider1234`), delivery dashboard access and online toggle: **PASS**
- **`e2e/e2e_store_pause.spec.js`**: Owner live store order reception pause toggle: **PASS**
- **`e2e/e2e_location_manual.spec.js`**: Location fallback and address selection when GPS is disabled: **PASS**

---

## 2. Root Cause Bugs Identified & Resolved

| Bug # | Component | Failure Observed | Root Cause | Fix Applied |
| :--- | :--- | :--- | :--- | :--- |
| **BUG-01** | `App.jsx` | Blank white screen on `/owner/*` and React crash: `Rendered fewer hooks than expected` | `MainLayout` had an early return at line 62 for `/owner/*` before `useEffect` at line 82, violating the React Rules of Hooks. | Reordered hooks in `MainLayout` so all hooks (`useAuth`, `useLocation`, `useUserLocation`, `useEffect`) execute unconditionally before early returns. |
| **BUG-02** | `Button.jsx` | `Element type is invalid: expected a string or composite component but got: <LogOut />` | `Button.jsx` assumed the `icon` prop was always a React component class (`<Icon />`), crashing when components passed a pre-rendered JSX element (`<LogOut size={16} />`). | Updated `Button.jsx` to dynamically support both component classes and instantiated JSX elements via `React.isValidElement(Icon) ? Icon : <Icon />`. |
| **BUG-03** | `OwnerRestaurantSerializer` | Image uploads in multipart form caused `TypeError: cannot pickle 'BufferedRandom' instances` in Python 3.12 | Calling `request.data.copy()` on DRF `MultiPartParser` `QueryDict` invokes `copy.deepcopy`, which cannot serialize active open file handles. | Replaced naive `.copy()` with a safe extraction helper that falls back to shallow `.dict()` without attempting deep copy on file handles. |
| **BUG-04** | `OwnerRestaurantSerializer` | Missing validation for delivery radius and restaurant operating hours | Delivery radius was unconstrained and opening hours permitted invalid closing times before opening times. | Implemented `validate()` enforcing delivery radius strictly between 1 and 25 km and closing time strictly after opening time. |
| **BUG-05** | `RestaurantDetailSerializer` | `KeyError: 'name'` when accessing categories | Serializer returned `'category'` key while tests and frontend components expected `'name'`. | Updated `get_categories` to provide both `'name'` and `'category'` aliases. |
| **BUG-06** | `DeliveryOrderStatusView` | HTTP 404 instead of HTTP 403 when unassigned rider attempted order status change | Query filtered `pk=pk, delivery_partner=request.user` in a single get query, returning 404 for existing orders assigned to other riders. | Split into two checks: order lookup (404 if missing) followed by partner verification (403 if assigned to another partner). |
| **BUG-07** | `OwnerLiveOrdersView` | `updated_after` timestamp parameter returned stale orders | Datetime ISO string with `+` was decoded to space in query string by HTTP server, causing ISO parser mismatch. | Added normalization replacing space with `+` and parsing with `django.utils.dateparse.parse_datetime`. |
| **BUG-08** | `CustomerCreateOrderView` | Ambiguous error message when store paused | Returned generic "store closed" error message instead of specifically distinguishing order pause. | Added explicit check for `restaurant.is_accepting_orders` returning `f'{restaurant.name} is currently not accepting orders.'`. |
| **BUG-09** | `Login.jsx` | Form labels not associated with inputs for assistive tech | `<label>` lacked `htmlFor` and inputs lacked corresponding `id` attributes. | Added `htmlFor="username"` and `id="username"`, `htmlFor="password"` and `id="password"`. |
| **BUG-10** | `OrderDeliverView` / `delivery_views.py` | Mode check was case-sensitive (`mode == 'GPS'`) | Passing lowercase `'mode': 'gps'` bypassed GPS proximity check. | Added `mode = str(request.data.get('mode', 'GPS')).upper()` and updated error message to include 'GPS proximity check failed'. |
| **BUG-11** | `RiderProfile` / `models.py` | Missing `cancellations_count` attribute | Rider cancellation handler raised AttributeError when incrementing rider cancellations count. | Added `cancellations_count = models.PositiveIntegerField(default=0)` to `RiderProfile` with migration. |
| **BUG-12** | `SuperAdminCustomerListView` & `Customers.jsx` | DRF paginated response format not parsed in React state | `res.data` returns `{ results: [...] }` causing `customers.filter` TypeError. | Updated `Customers.jsx`, `Alerts.jsx`, `AuditLog.jsx`, and `Orders.jsx` to extract `res.data.results || res.data || []`. |
| **BUG-13** | `ProtectedRoute.jsx` & `Login.jsx` | `DELIVERY` vs `RIDER` role redirect | In the four-role model, canonical role is `RIDER`, causing rider to get redirected to home instead of `/delivery`. | Updated `Login.jsx` and `ProtectedRoute.jsx` to match both `RIDER` and `DELIVERY`. |

---

## 3. Four Roles & Order Lifecycle Test Suite (TC451 - TC493)

### A. Four Roles & Reset Command (`test_four_roles_reset_product.py`)
- TC451: Role choices are exactly CUSTOMER, RESTAURANT_OWNER, RIDER, SUPER_ADMIN - **PASS**
- TC452: Reset command refuses without --yes - **PASS**
- TC453: Reset command refuses in non-DEBUG mode - **PASS**
- TC454: Reset command creates backup file - **PASS**
- TC455: Reset command purges orders, events, reviews, notifications, payouts - **PASS**
- TC456: Reset command resets canonical accounts demo, owner1, rider1, superadmin - **PASS**
- TC457: Reset command resets restaurant and coordinates - **PASS**
- TC458: Non-owner cannot edit or delete menu item - **PASS**
- TC459: Non-owner cannot create or delete category - **PASS**
- TC460: Owner can create, edit, toggle and soft-delete menu item - **PASS**
- TC461: Owner can create, edit and delete category - **PASS**
- TC462: Super admin can create, edit, toggle and soft-delete menu item - **PASS**
- TC463: Super admin can create, edit and delete category - **PASS**
- TC464: Image URL accepts http:// and https:// - **PASS**
- TC465: Image URL rejects javascript:, data:, file:, blob: - **PASS**
- TC466: Image URL rejects strings over 500 characters - **PASS**

### B. Super Admin & Full Order Lifecycle (`test_superadmin_order_lifecycle.py`)
- TC467: Super admin sees all restaurants, riders and customers - **PASS**
- TC468: Super admin filters riders by online status and approval status - **PASS**
- TC469: Super admin approves a pending restaurant and a pending rider - **PASS**
- TC470: Super admin suspends and reactivates a rider - **PASS**
- TC471: Super admin unmasks rider contact with an audited reason - **PASS**
- TC472: Super admin searches nearby riders with 1-10 km radius and around filters - **PASS**
- TC473: Nearby riders list excludes offline, unapproved, and riders with >= 3 active orders - **PASS**
- TC474: Super admin reassigns rider of an active order - **PASS**
- TC475: Super admin cancels an order with reason and processes customer refund - **PASS**
- TC476: Rider cancels an accepted order before pickup (reason required) - **PASS**
- TC477: Cancelling rider is excluded from subsequent dispatch waves - **PASS**
- TC478: Rider cancellation increments cancellations count and triggers AdminAlert - **PASS**
- TC479: Super admin blocks a abusive customer with reason - **PASS**
- TC480: Blocked customer cannot place new orders - **PASS**
- TC481: Super admin unblocks customer - **PASS**
- TC482: Reassign and cancel write audit rows with a reason - **PASS**
- TC483: Customer books one order and sees the confirmation - **PASS**
- TC484: Owner accepts, prepares, and marks ready - **PASS**
- TC485: Live orders list updates with polling - **PASS**
- TC486: Nearby active online riders receive dispatch offer - **PASS**
- TC487: Rider accepts order and status moves to OUT_FOR_DELIVERY - **PASS**
- TC488: Customer and rider see matching 4-digit delivery OTP - **PASS**
- TC489: Rider marks delivered with incorrect OTP is rejected (400) - **PASS**
- TC490: After 3 failed OTP attempts, order is locked and AdminAlert created - **PASS**
- TC491: Correct OTP but rider far away is blocked in GPS mode - **PASS**
- TC492: After delivery locations cleared, earnings and notifications created - **PASS**
- TC493: Super admin dashboard and audit log show the delivered order - **PASS**

### C. Playwright End-to-End Suite (`four-roles-order-flow.spec.js`)
- Four Role Access Boundaries & Redirects: **PASS**
- SuperAdmin Dashboard Modules & Monitoring Panel: **PASS**

---

## 3. How to Run the Test Suites

### Run All Tests (Root Script)
```powershell
# In PowerShell (from project root)
.\run_all_tests.ps1
```
Or via Batch script:
```cmd
run_all_tests.bat
```

### Run Individual Test Suites
```powershell
# 1. Backend Django Tests (76 tests)
cd food-delivery/backend
.\venv\Scripts\python.exe manage.py test food.tests

# 2. Frontend Vitest Tests (Unit & Component)
cd food-delivery/frontend
npm test

# 3. End-to-End Playwright Tests (Chromium)
cd food-delivery/frontend
npm run test:e2e
```
