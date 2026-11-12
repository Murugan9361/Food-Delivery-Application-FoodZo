# 🍛 FoodZo – Premium Swiggy-Style Food Delivery Platform

FoodZo is an enterprise-grade, modular, high-performance food delivery web application built with **Django REST Framework** + **React 18 (Vite)**, inspired by modern platforms like Swiggy and Zomato.

---

## 🌟 Modules & Core Features

### 1. Restaurant Owner Panel (Module A)
- **Role & Approval**: Distinct `RESTAURANT_OWNER` role. New partners register with restaurant details and start in pending status until superuser approval in Django admin.
- **Live Dispatch Kanban**: Real-time board with 4 workflow stages (`PLACED` ➔ `ACCEPTED` / `PREPARING` ➔ `READY` ➔ `OUT_FOR_DELIVERY`).
- **Web Audio Alert**: High-priority chime alert when new orders arrive.
- **Menu Catalog CRUD**: Category drag & drop ordering, food type pills (Veg/Non-Veg/Egg), spice level scale (0-3), quick in-stock availability switch.
- **Dish Customization Builder**: Configure portion variants (Half/Full) and add-on groups (Gravies, Sides) with min/max selection rules.
- **Store Promotions**: Create and manage restaurant-specific discount coupons.
- **Customer Reviews**: Star-rating breakdown and direct owner reply functionality.
- **Analytics & Reporting**: Daily revenue trend chart, peak hours distribution bar chart, top 5 selling dishes, and CSV order history export.
- **Settlement Hub**: Daily payout records showing gross sales, commission deduction, and net store payout.
- **Store Configuration**: Working hours, prep time, and delivery radius slider with interactive map.

### 2. Location-Aware Custom Maps (Module B)
- **Themed Map Styles**: Custom Swiggy-inspired JSON map styles (light & dark mode) with muted land, hidden POIs, and branded orange road highlights.
- **Branded Markers**: Custom SVG restaurant pins with logo & ETA bubbles, pulsing blue customer dot, animated heading-aware delivery bike marker, and destination pin.
- **Device GPS Geolocation**: `useUserLocation` hook with permission state tracking (`prompt`, `granted`, `denied`), 10-minute localStorage caching, and zero initial blocking.
- **LocationGate**: Pre-permission explanation modal with fallback to manual map pinning.
- **Map View & Synced Carousel**: Seamless toggle between List View and Map View on the Home page, with horizontal card carousel synced to map markers.
- **Proximity & Radius Enforcement**: Server-side haversine validation ensuring orders are within the restaurant's delivery radius.

### 3. Customer Experience & Micro-Interactions (Module C)
- **Dish Customization Sheet**: Bottom drawer for portion sizes, add-ons, and cooking notes with dynamic price recalculation.
- **Delivery Slot Scheduling**: Choose between "Deliver Now" (30-35 mins) or "Schedule for Later" (datetime picker).
- **FoodZo Cash Wallet**: Digital wallet with balance card, instant test top-up, 1-click checkout, and instant automated refund on cancellation.
- **Referral Rewards**: Unique profile referral codes with 1-click clipboard copy.
- **Voice Search**: Hands-free search powered by the Web Speech API (`SpeechRecognition`).
- **In-App Notifications**: Notification bell in header with unread counter and drawer list.
- **Confetti Explosion**: Rewarding celebratory confetti burst on successful checkout.

---

## 🚀 Getting Started on Windows

### 1. Backend Setup

```powershell
cd "food-delivery\backend"

# Create virtual environment & activate
python -m venv venv
.\venv\Scripts\activate

# Install requirements
pip install -r requirements.txt

# Run migrations & seed demo data
python manage.py makemigrations food
python manage.py migrate
python manage.py seed_data

# Run 20 comprehensive unit tests
python manage.py test food --verbosity=2

# (Optional) Run auto-cancel stale orders command
python manage.py auto_cancel_orders

# Start backend server
python manage.py runserver 8000
```
> Backend runs at: **http://127.0.0.1:8000** | Django Admin: **http://127.0.0.1:8000/admin**

---

### 2. Frontend Setup

```powershell
cd "food-delivery\frontend"

# Install packages
npm install

# Build check
npm run build

# Start dev server
npm run dev
```
> App runs at: **http://localhost:5173**

---

## 🔑 Test Logins & Credentials

| Role | Username | Password | Dashboard URL | Notes |
|---|---|---|---|---|
| **Restaurant Owner (Approved)** | `owner1` | `owner1234` | http://localhost:5173/owner | Owns Anjappar Chettinad, live orders, analytics |
| **Restaurant Owner (Pending)** | `owner2` | `owner2345` | http://localhost:5173/owner | Demonstrates pending verification screen |
| **Customer** | `demo` | `demo1234` | http://localhost:5173 | Has ₹200 wallet balance, saved addresses |
| **Delivery Partner (Primary)** | `rider` | `rider1234` | http://localhost:5173/delivery | Live GPS trip mode, earnings hub |
| **Delivery Partner (Rider 1)** | `rider1` | `rider1234` | http://localhost:5173/delivery | Competing rider seeded within 2 km of restaurant |
| **Delivery Partner (Rider 2)** | `rider2` | `rider1234` | http://localhost:5173/delivery | Competing rider for concurrent dispatch testing |
| **Admin (Superuser)** | `admin` | `admin1234` | http://127.0.0.1:8000/admin | Restaurant approval action & model administration |

---

## 🧪 Comprehensive Automated Test Suite (TC001 - TC310)

FoodZo includes a comprehensive automated test suite covering all **310 test cases** across backend API, frontend components, and Playwright end-to-end browser flows.

### Run All Tests at Once
In project root:
```powershell
# In PowerShell:
.\run_all_tests.ps1

# Or in Windows Command Prompt:
run_all_tests.bat
```

### Run Tests by Layer

#### 1. Backend Django Tests (209 tests across 16 test modules)
```powershell
cd food-delivery\backend
.\venv\Scripts\python.exe manage.py test food.tests
```

#### 2. Frontend Vitest Tests (23 Unit & Component tests)
```powershell
cd food-delivery\frontend
npm test
```

#### 3. Playwright Multi-Role End-to-End Tests (9 browser specs)
*Note: Requires both backend and frontend servers running.*
```powershell
cd food-delivery\frontend
npm run test:e2e
```
Or run the dedicated 3-role concurrent order lifecycle spec:
```powershell
npx playwright test e2e/order-lifecycle.spec.js
```

---

## 🗺️ Google Maps Integration & Setup Guide

### 1. Google Cloud Console Configuration
1. Open the [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select your Google Cloud project.
3. Link an active **Billing Account** (Google Maps Platform requires billing to be enabled; free monthly credit is provided by Google).
4. Navigate to **APIs & Services > Library** and enable the following 4 APIs:
   - **Maps JavaScript API** (Interactive rendering, custom HTML markers, overlay views)
   - **Places API** & **Places API (New)** (Places autocomplete with session tokens and prediction queries)
   - **Geocoding API** (Reverse address lookup for GPS coordinates and draggable pins)
   - **Directions API** (Route calculation, distance, duration, and driving polyline)
5. Navigate to **APIs & Services > Credentials** and edit your API Key:
   - Under **Application restrictions**, choose **Websites**.
   - Add your authorized website referrers:
     - `http://localhost:5173/*`
     - `http://127.0.0.1:5173/*`
     - (And your production domain if deploying)

### 2. Environment Configuration
1. In `food-delivery/frontend/`, copy the example file:
   ```powershell
   cd food-delivery\frontend
   cp .env.example .env
   ```
2. Open `.env` and set your key:
   ```env
   VITE_GOOGLE_MAPS_API_KEY=your_actual_api_key_here
   ```
   *(Note: The key lives ONLY in `frontend/.env`. It is ignored by git and never committed).*

### 3. Verification with Diagnostics Suite (`/dev/maps-check`)
Start the frontend development server and open:
👉 **`http://localhost:5173/dev/maps-check`**

The built-in diagnostics suite runs 5 automated checks:
1. Maps JavaScript API load and DOM map rendering
2. Places Autocomplete predictions for "Anna Nagar Chennai"
3. Geocoding reverse lookup for `13.0827, 80.2707`
4. Directions API route calculation between two points in Chennai
5. Browser device geolocation permission status & GPS coordinates

*(Note: If no key is set or services fail, FoodZo displays a friendly offline placeholder and allows manual address entry without crashing).*

---

## 📱 Mobile Testing & Real GPS (HTTPS via ngrok)

Modern mobile browsers require HTTPS for the Geolocation API. To test real device GPS on mobile phones:

```powershell
# Terminal 1 - Backend:
ngrok http 8000

# Terminal 2 - Frontend:
ngrok http 5173
```
Ensure `ALLOWED_HOSTS = ['*']` is set in `backend/config/settings.py` and access the HTTPS frontend URL on your mobile browser.

---

## 🔍 Order Flow Tracer & Verification (H1..H10)

FoodZo includes an enterprise-grade Order Flow Tracer that audits every hop in the lifecycle from placement to post-delivery while preserving complete privacy (never leaking raw OTP, passwords, or phone numbers):

- **CLI Management Command**:
  ```powershell
  python manage.py trace_order <order_id>
  ```
  *(Omitting `<order_id>` prints system readiness, owner store status, and rider feed eligibility).*

- **Super Admin Order Inspection**:
  - Live API: `GET /api/superadmin/orders/<id>/trace/`
  - UI Drawer: Super Admin `Live Orders` drawer features an **Inspect Order Flow Trace (H1..H10)** button with modal status badges and rider feed breakdown.

- **Automated Test Suites**:
  - TC859–TC917 Hop-by-hop full lifecycle tests:
    ```powershell
    python manage.py test food.tests.test_order_flow_hops
    ```
  - TC826–TC858 Rider Live Feed tests:
    ```powershell
    python manage.py test food.tests.test_rider_feed
    ```

---

## 📲 Multi-Channel SMS & Email Notifications (Twilio & SMTP)

FoodZo features an enterprise-grade multi-channel notification engine powered by Twilio SMS and SMTP email, covering seven key customer moments:
1. `ORDER_PLACED` – Immediate order confirmation with total in Rs. and signed short tracking link (`/t/<token>/`).
2. `ORDER_ACCEPTED` – Kitchen accepted notification with estimated prep time.
3. `DELIVERY_OTP` – 4-digit secret delivery handover code dispatched when order moves to `OUT_FOR_DELIVERY`.
4. `DELIVERY_OTP_REISSUED` – Dispatched if customer regenerates the PIN (max 3 times, 60s cooldown) or when rider is reassigned.
5. `ORDER_DELIVERED` – Handover completion thank-you notice with rating link.
6. `ORDER_REJECTED` – Polite cancellation notice with reason and refund status.
7. `ORDER_CANCELLED` – Cancellation notification with instant refund confirmation.

### 1. Environment Configuration (`backend/.env`)

```env
# SMS Gateway Settings
SMS_BACKEND=console                 # 'console' for dev/testing, 'twilio' for production live
SMS_ENABLED=True                    # Master toggle for SMS channel
SMS_BRAND=FoodZo                    # Brand prefix for SMS templates
SMS_DEFAULT_COUNTRY=IN              # E.164 normalization country (+91 for India)

# Twilio Credentials (Secrets stay strictly in .env, never in source/commits)
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy
TWILIO_FROM_NUMBER=+1xxxxxxxxxx     # Or TWILIO_MESSAGING_SERVICE_SID=MGxxxx
TWILIO_STATUS_CALLBACK_URL=https://your-domain.ngrok-free.app/api/webhooks/twilio/status/

# SMTP Email Settings
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend   # Or smtp in prod
DEFAULT_FROM_EMAIL=no-reply@foodzo.com
```

### 2. Twilio Status Webhook & ngrok Testing

Twilio notifies the server of SMS transitions (`queued` ➔ `sent` ➔ `delivered` or `failed`) via an unauthenticated, CSRF-exempt endpoint with strict HMAC `RequestValidator` verification and 120/min throttling:

```powershell
# Expose backend port 8000
ngrok http 8000

# Set TWILIO_STATUS_CALLBACK_URL in backend/.env:
TWILIO_STATUS_CALLBACK_URL=https://<your-ngrok-subdomain>.ngrok-free.app/api/webhooks/twilio/status/
```

### 3. Twilio Trial Account Note (Error 21608)

> **Important:** On Twilio Trial accounts, outbound SMS messages can **only be sent to pre-verified caller IDs**. If an SMS is dispatched to an unverified number, Twilio returns API Error `21608` (*"The number is unverified"*). FoodZo automatically captures this error code and presents actionable troubleshooting hints in the Super Admin **Notification & SMS Audit Logs** table.

### 4. Indian Carrier DLT Registration

For commercial delivery in India:
- Messages must use GSM-7 encoding (160 characters per segment). FoodZo uses `"Rs."` rather than the Unicode `"₹"` symbol to avoid 70-character UCS-2 segmentation.
- Entity & Header IDs and template IDs can be specified in `SMS_TEMPLATE_IDS` in `backend/config/settings.py`.

### 5. Automated Notification Test Suite

Run the full suite of 37 comprehensive backend notification tests (TC921–TC958 + E2E-N1..N6):

```powershell
cd backend
python manage.py test food.tests.test_twilio_sms_notifications
```

---

## 🔒 Duplicate-Identifier Handling & Retention Policy (TC959..TC989)

FoodZo features an enterprise-grade duplicate-identifier protection system across active and soft-deleted accounts:

### 1. Identifier Retention Policy
- Soft-deleted users reserve their identifiers (`username`, `email`, `phone`, rider `vehicle_number`, owner `fssai_number`, restaurant `name`) for `identifier_retention_days` in `PlatformSetting` (default: 30 days, range 0–365, editable via Super Admin settings).
- Setting `identifier_retention_days = 0` releases identifiers immediately upon soft-delete.
- All uniqueness checks inspect active and soft-deleted rows, case-insensitively, with phone normalized to E.164 (`+91XXXXXXXXXX`) and email trimmed and lowercased.

### 2. Management Commands
- **Automatic Retention Expiration & Identifier Release**:
  ```powershell
  python manage.py release_deleted_identifiers [--dry-run]
  ```
  Anonymizes expired soft-deleted users (`deleted_<id>`, `deleted+<id>@invalid.local`, phone cleared) and writes `AuditLog` rows. Also runs lazily when a collision hits an expired account.

### 3. API Error Response Shape (HTTP 400)
When duplicate identifiers are submitted, the API returns a structured 400 error reporting all conflicting fields at once:
```json
{
  "code": "duplicate",
  "errors": {
    "username": ["This username is already taken. Please choose another."],
    "email": ["This email is already registered. Log in or reset your password."],
    "phone": ["This phone number is already registered. Log in or reset your password."]
  },
  "details": {}
}
```
For Super Admin endpoints, `details` includes rich restoration metadata:
```json
{
  "code": "duplicate",
  "errors": {
    "email": ["This email belongs to a deleted account (deleted on 2026-11-12, identifiers reserved until 2026-12-12)."]
  },
  "details": {
    "email": {
      "is_deleted": true,
      "user_id": 60,
      "name": "Karthik Raja",
      "deleted_at": "2026-11-12T07:31:59Z",
      "release_on": "2026-12-12T07:31:59Z",
      "can_restore": true
    }
  }
}
```

### 4. Automated Duplicate Identifier Test Suite
```powershell
cd backend
python manage.py test food.tests.test_duplicate_identifiers
```

---

## 🛠️ Complete Application Flow, Address Marking & Super Admin Auditing

### 1. Mail & SMS Configuration Diagnostic Tools (Part A)
- **Email Diagnostics**:
  ```powershell
  python manage.py check_email --to <recipient_email>
  ```
  Inspects loaded `.env`, verifies TLS/SSL settings, executes DNS and TCP connection handshake, prints exact SMTP login code, and checks sender vs login consistency with masked outputs.

- **SMS Diagnostics**:
  ```powershell
  python manage.py check_sms --to <recipient_phone>
  ```
  Validates `SMS_BACKEND`, verifies E.164 sender format, performs read-only Twilio API credential check (no SMS sent), and maps Twilio error codes (21608, 21211, 21612, 30007) to user-friendly resolution advice.

- **Optional Live Verification**:
  ```powershell
  $env:RUN_LIVE="1"
  $env:LIVE_TEST_EMAIL="admin@test.com"
  $env:LIVE_TEST_PHONE="+919876543210"
  python scripts/live_check.py
  ```
  Safely gated by environment variables; sends exactly 1 real test email and 1 real test SMS.

### 2. Rider Address Marking & Drop Point Verification (Part B)
- **DeliveryPin**: Enables riders to place exact delivery pins (`DROP_POINT`, `LANDMARK`) with gate, floor, and landmark instructions.
- **AddressIssue**: Allows riders to report `WRONG_PIN`, `INCOMPLETE`, or `NOT_FOUND` address issues, triggering real-time SMS alerts to customers.
- **Customer Drop Point Confirmation**: Customers can approve or adjust drop pins directly on the live tracking page (`/orders/<id>`).
- **Verified Drop Points**: Approved pins automatically save to the customer's saved address upon delivery completion, streamlining all future orders.
- **24-Hour Privacy Cleanup**:
  ```powershell
  python manage.py cleanup_delivery_pins
  ```
  Purges temporary delivery pins older than 24 hours post-delivery while preserving permanent verified address drop points.

### 3. Super Admin Button Audit & Registry (Part C)
- **Central Registry**: `buttonRegistry.json` (available in both `backend/food/data/` and `frontend/src/pages/superadmin/`) registers 45 controls across all 11 Super Admin areas.
- **Stable Test Identifiers**: Every control possesses a deterministic `data-testid="sa-<page>-<action>"`.
- **Reason & Audit Enforcement**: Destructive actions (deactivate, suspend, delete, force offline, reassign, cancel) strictly require a human justification and record an immutable `AuditLog` row.
- **Audit Documentation**: Detailed in `BUTTON_REPORT.md`.

### 4. Automated Flow Test Suites (Part D)
Run all comprehensive flow suites:
```powershell
cd backend
python manage.py test food.tests.test_flow_configuration_checks --keepdb
python manage.py test food.tests.test_flow_order_messages --keepdb
python manage.py test food.tests.test_flow_address_marking --keepdb
python manage.py test food.tests.test_flow_superadmin_buttons --keepdb
python manage.py test food.tests.test_flow_access_regression --keepdb
```
*(Total: 102 unit/integration tests passing 100%).*



