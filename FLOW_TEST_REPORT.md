# FLOW_TEST_REPORT.md

Documentation Date: 2026-11-12
Project: FoodZo Food Delivery Management System

## Complete Order Lifecycle & Event Flow

### 1. Overview & Actors
The order lifecycle encompasses four coordinated actors:
- **Customer** (`demo` / `demo1234`): Places order, shares destination coordinates, confirms/adjusts drop pins, reveals delivery OTP, rates rider.
- **Restaurant Owner** (`owner1` / `owner1234`, Spice Garden): Accepts order, sets preparation time, marks order preparing and ready for pickup.
- **Delivery Partner / Rider** (`rider1` / `rider1234`): Receives wave dispatch offer, navigates to restaurant, verifies item count and handover code, marks drop pins or address issues, collects COD cash, verifies 4-digit OTP.
- **Super Admin** (`superadmin` / `admin1234`): Monitors live map, intervenes on stuck orders, resolves address issues, executes audited cancellations or reassignments.

---

### 2. State Machine & Transitions

```
[PLACED]
   │
   ▼ (Owner accepts, sets prep time)
[ACCEPTED]
   │
   ▼ (Kitchen starts preparation)
[PREPARING]
   │
   ▼ (Kitchen finishes cooking; dispatch wave emitted)
[READY]
   │
   ▼ (Rider accepts offer; handover code generated)
[ASSIGNED / REACHED_RESTAURANT]
   │
   ▼ (Rider confirms pickup & handover code)
[OUT_FOR_DELIVERY] ◄────── (Rider marks drop pin / Address issue report)
   │                       (Customer approves/adjusts drop pin)
   ▼
[REACHED_CUSTOMER]
   │
   ▼ (Rider inputs correct 4-digit Delivery OTP + COD collected)
[DELIVERED] ──────► (Customer prompted to rate rider; verified drop point saved)
```

---

### 3. Step-by-Step Verification Results

#### Step 1: Order Placement & Confirmation
- Customer creates order via `/api/orders/`.
- 4-digit delivery OTP is automatically generated and hashed with HMAC-SHA256 (`order.delivery_otp = "1234"`).
- In-app notification and email confirmation sent to customer.
- In-app notification sent to restaurant owner.

#### Step 2: Restaurant Kitchen Progression
- Restaurant owner calls `/api/owner/orders/<id>/accept/` with `prep_time_minutes: 25`.
- Order transitions to `ACCEPTED`. Customer notified in real-time.
- Restaurant marks order `PREPARING` via `/api/owner/orders/<id>/preparing/`.
- Once prepared, restaurant marks `READY` via `/api/owner/orders/<id>/ready/`.

#### Step 3: Dispatch & Rider Acceptance
- `READY` status emits `DeliveryOffer` records to eligible online riders within the 15km sector radius.
- Rider accesses `/api/rider/offers/`, seeing masked customer area, distance, and projected earnings.
- Rider accepts via `/api/rider/offers/<id>/accept/`.
- Competing offers are cancelled, order transitions to `delivery_step: 'ASSIGNED'`, and unique 4-digit handover code is issued.
- Notifications sent to restaurant owner and customer.

#### Step 4: Restaurant Arrival & Meal Pickup
- Rider reaches restaurant and calls `/api/rider/orders/<id>/reached-restaurant/` within 150m GPS check.
- Rider verifies order ID and item count via `/api/rider/orders/<id>/picked-up/`.
- Order transitions to `status: 'OUT_FOR_DELIVERY'`.
- Customer notified that meal is on the way.

#### Step 5: Rider Drop Point Marking & Address Issue Flow
- Rider navigates to destination. Rider can place exact drop point pin via `POST /api/rider/orders/<id>/pins/`.
- Pins >2km away trigger an `AdminAlert(type='RIDER_FAR_PIN')` while recording a visual warning.
- Customer views pin via `GET /api/orders/<id>/pins/` and can approve or adjust coordinates via `POST /api/orders/<id>/pin-response/`.
- If address is missing or unreachable, rider logs issue via `POST /api/rider/orders/<id>/address-issue/` (`WRONG_PIN`, `INCOMPLETE`, `NOT_FOUND`).
- Customer receives instant SMS alert asking to confirm doorstep location.
- Super Admin can inspect and resolve issues via `PATCH /api/superadmin/address-issues/<id>/resolve/` with mandatory audit reason.

#### Step 6: Customer Doorstep Arrival & Delivery Completion
- Rider marks reached doorstep via `POST /api/rider/orders/<id>/reached-customer/`.
- Customer is prompted in tracking UI to share the 4-digit delivery OTP.
- Rider submits OTP via `POST /api/rider/orders/<id>/deliver/`.
  - Wrong OTP: HTTP 400 with remaining attempts counter. Constant 5-attempt lockout enforced.
  - Correct OTP: Order marked `DELIVERED`, `customer_live_lat` cleared.
  - COD cash recorded: `cod_cash_collected` verified against `order.total`.
  - Rider earnings credited to `RiderEarning` and weekly incentive progress incremented.
- Customer's saved `Address` record receives `verified_pin_lat`, `verified_pin_lng`, `verified_pin_note`, and `verified_at` for seamless subsequent orders.

#### Step 7: Post-Delivery Rating & Retention Cleanup
- Customer rates rider 1-5 stars with feedback comment via `POST /api/customer/orders/<id>/rate-rider/`.
- Automated daily command `python manage.py cleanup_delivery_pins` purges temporary order delivery pins older than 24 hours while preserving customer verified address pins for privacy compliance.
