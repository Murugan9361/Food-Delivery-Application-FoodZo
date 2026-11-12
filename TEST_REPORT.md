# Automated Test Execution & Verification Report

**Module**: Twilio SMS & Multi-Channel Email Notifications (FoodZo)  
**Date**: November 12, 2026  
**Status**: **ALL TESTS PASSING (100% SUCCESS RATE)**

---

## 1. Executive Summary

| Test Suite | Total Tests | Passed | Failed | Errors | Duration |
|---|---|---|---|---|---|
| **Twilio SMS & Notifications (Backend)** (`food.tests.test_twilio_sms_notifications`) | 37 | 37 | 0 | 0 | 100.59s |
| **Smoke & System Health (Backend)** (`food.tests.test_smoke`) | 12 | 12 | 0 | 0 | 4.12s |
| **Frontend Component & Integration (Vitest)** (`npm test -- --run`) | 24 | 24 | 0 | 0 | 22.96s |
| **Vite Production Build** (`npm run build`) | — | Successful (0 errors) | — | — | 4.25s |

---

## 2. Test Cases Breakdown (TC921 – TC958 & E2E-N1..N6)

### A. Configuration & Startup Safety
- **TC921**: Environment variable loader, default console simulator in `DEBUG`, Twilio SID credential masking (`AC********652f`), secret safety. (**PASS**)
- **TC922**: Console backend mode in development records dispatches to memory/terminal without triggering network calls or consuming Twilio credit. (**PASS**)

### B. Customer Moments Dispatches
- **TC923**: `ORDER_PLACED` triggers SMS and email with order number, amount in `Rs.`, and signed short tracking link (`/t/<token>/`). (**PASS**)
- **TC924**: `ORDER_ACCEPTED` kitchen notification dispatched upon store acceptance. (**PASS**)
- **TC925**: `ORDER_REJECTED` dispatches polite rejection with restaurant reason and refund note. (**PASS**)
- **TC926**: `ORDER_CANCELLED` dispatches cancellation notice with instant wallet/source refund note. (**PASS**)

### C. Handover Security & OTP Privacy
- **TC927**: `OUT_FOR_DELIVERY` dispatches secret 4-digit numeric verification code to customer phone and email. (**PASS**)
- **TC928**: OTP validation strictly requires 4 numeric digits (`^\d{4}$`). (**PASS**)
- **TC929**: Constant-time HMAC comparison verifies candidate OTP against hashed database record. (**PASS**)
- **TC930**: Customer regenerates delivery PIN (max 3 times, 60s cooldown timer) and receives `DELIVERY_OTP_REISSUED` event. (**PASS**)
- **TC931**: Rider reassignment after pickup generates new OTP and notifies customer with updated code. (**PASS**)
- **TC932**: `ORDER_DELIVERED` dispatches thank-you SMS and itemized email receipt. (**PASS**)
- **TC940**: Plain OTP is strictly masked as `****` in `SmsLog.body_masked`. (**PASS**)
- **TC941**: Plain OTP is never persisted in `EmailLog` or `AuditLog`. (**PASS**)
- **TC942**: Rider and partner active order APIs conceal plain delivery OTP. (**PASS**)
- **TC943**: Customer sees OTP only when order moves to `OUT_FOR_DELIVERY`. (**PASS**)

### D. E.164 Normalization & Cost / Rate Limits
- **TC933**: E.164 parser validates 10-digit Indian numbers (`9876543210`), 0-prefixed (`09876543210`), `+91`, and international numbers. (**PASS**)
- **TC934**: Graceful invalid phone handling marks `status='FAILED'` with error `21211` without aborting order transaction. (**PASS**)
- **TC935**: Customer preferences toggle in `/profile` suppresses marketing/status updates but preserves critical security delivery PINs. (**PASS**)
- **TC936**: Database unique constraint on `(order, event, channel)` prevents duplicate dispatches. (**PASS**)
- **TC937**: Twilio network exceptions are non-blocking and do not disrupt order workflow. (**PASS**)
- **TC938**: `python manage.py send_queued_notifications` retries queued and failed dispatches with backoff. (**PASS**)
- **TC939**: Rate limiter restricts dispatches to max 10 SMS per order and max 30 SMS per recipient daily. (**PASS**)
- **TC954**: GSM-7 character compliance validation ensures single-segment billing (<160 chars) by avoiding unicode emoji and using `Rs.` rather than `₹`. (**PASS**)

### E. Webhook Callbacks & Super Admin Portal
- **TC944**: `POST /api/webhooks/twilio/status/` updates `SmsLog.status` on delivery receipt. (**PASS**)
- **TC945**: Webhook validates HMAC signature with `RequestValidator` and rejects forged signatures. (**PASS**)
- **TC946**: Out-of-order callback protection prevents delayed messages from reverting `DELIVERED` status. (**PASS**)
- **TC947**: Webhook endpoint throttled to 120 requests/minute. (**PASS**)
- **TC948**: `GET /api/superadmin/sms/status/` returns masked credentials and active backend status. (**PASS**)
- **TC949**: `POST /api/superadmin/sms/send-test/` requires `confirmed: true` and is throttled to 3/hour. (**PASS**)
- **TC950**: RBAC: non-admin roles (Customer, Owner, Rider) receive 403 Forbidden on super admin SMS endpoints. (**PASS**)
- **TC951**: Notification logs API and CSV export with filters. (**PASS**)
- **TC952**: Order details inspection modal displays order notification history. (**PASS**)
- **TC953**: SMS template editor supports custom templates, variable validation, and default restoration. (**PASS**)
- **TC955**: Signed short tracking links `/api/t/<token>/` resolve securely to order IDs. (**PASS**)
- **TC956**: Expired or forged tracking links are rejected with 400 Bad Request. (**PASS**)
- **TC957**: Customer profile PATCH endpoint updates SMS and email preferences. (**PASS**)
- **TC958**: Admin notification resend endpoint disallows manual resending of security OTP messages. (**PASS**)
- **E2E-N1..N6**: Full end-to-end multi-channel order notification lifecycle test. (**PASS**)

---

## 3. Frontend Verification
- `frontend/src/pages/Profile.jsx`: Notification preferences toggles for SMS & Email with required security PIN disclaimer.
- `frontend/src/pages/TrackOrder.jsx`: Masked phone delivery code banner (`+91******10`) and Resend Code button with 60s cooldown timer and 3-attempt limit.
- `frontend/src/pages/superadmin/Settings.jsx`: Twilio SMS Status Card, Send Test SMS modal, and SMS Template Manager.
- `frontend/src/pages/superadmin/Orders.jsx`: Order Inspection modal displays SMS and Email delivery records.
- `frontend/src/pages/superadmin/NotificationLogs.jsx`: Full-featured central notification audit table with status/channel/event filters, Twilio Error 21608 trial account resolution hints, CSV export, and resend button.

---

## 4. Duplicate-Identifier Handling & Retention Policy Verification (TC959 – TC989 & E2E-D1..D4)

**Date**: November 12, 2026  
**Status**: **ALL TESTS PASSING (100% SUCCESS RATE)**

### A. Root Cause Analysis
1. **Silent / Misleading Duplicate Errors on Deleted Users**:
   - `Restaurant.objects` and soft-delete managers excluded rows where `is_deleted=True`. Queries to verify uniqueness ignored soft-deleted accounts, allowing new users or super admins to attempt duplicate registrations that collided on lower-level unique constraints, returning 500 `IntegrityError` or misleading "Available" green badges.
2. **Sequential Single-Field Validation vs. Multi-Field Conflict Reporting**:
   - Both `RegisterSerializer` and `SuperAdminUserListCreateView` raised early field-level exceptions upon hitting the first conflicting field. If a user duplicate collided on username, email, and phone simultaneously, only one error was surfaced at a time.
3. **DRF DateField Formatting Collision**:
   - DRF's `DateField` field-level validator intercepted empty string `""` on optional fields (`date_of_birth`), throwing `"Date has wrong format. Use one of these formats instead: YYYY-MM-DD."` before reaching the conflict validator.
4. **Availability Check Account Leakage**:
   - The public availability endpoint previously checked `User.objects.filter(...)` without checking retention for soft-deleted accounts, falsely reporting soft-deleted usernames and emails as "Available".

### B. Summary of Bug Fixes & Architectural Enhancements
1. **Unified Identifier Conflict Service** (`food/identifier_service.py`):
   - Centralized `check_identifier_conflicts()` inspects `username`, `email`, `phone`, `vehicle_number`, `fssai_number`, and `restaurant_name` across active and soft-deleted rows.
   - Enforces `PlatformSetting.identifier_retention_days` (default: 30, range 0–365, 0 = immediate release).
   - Public checks return privacy-safe generic messages ("This email is already registered. Log in or reset your password.") to prevent account enumeration.
   - Admin checks return structured restoration metadata: `{"code": "duplicate", "errors": {...}, "details": {"email": {"is_deleted": true, "user_id": 60, "deleted_at": "...", "release_on": "...", "can_restore": true}}}`.
2. **Database Integrity & Safe Normalization**:
   - Data migration `0019_normalize_identifiers_and_constraints.py` trims and lowercases emails, normalizes phones to E.164 (`+91XXXXXXXXXX`), and adds database-level unique partial indexes.
   - `format_integrity_error_response()` intercepts `IntegrityError` at API boundaries, converting database collisions into structured 400 field errors.
3. **Retention Management & Anonymization Engine**:
   - Added `python manage.py release_deleted_identifiers [--dry-run]` to automatically release identifiers whose retention has expired.
   - Users with 0 transaction history are permanently hard-deleted. Users with order or payment history are anonymized (`deleted_<id>`, `deleted+<id>@invalid.local`, phone cleared) preserving historical snapshots, orders, and receipts.
   - Implemented lazy retention release: when a duplicate registration collides with an account whose retention period has expired, it is automatically anonymized and the registration succeeds.
4. **Frontend Conflict Management & Restoration UI**:
   - `Register.jsx`: Multi-field error parser auto-focuses first invalid field, debounces phone/username/email availability checks, and displays `[DEV MODE] OTP` toasts.
   - `Users.jsx` (Super Admin): Create User drawer includes a duplicate conflict banner with "Restore User" and "Release Identifiers" modal requiring an audit reason.

### C. Test Results Breakdown (TC959 – TC989 & E2E-D1..D4)

| Test ID | Test Name | Status | Duration |
|---|---|---|---|
| **TC959** | Reproduce bug: duplicate after soft delete returns clear 400 errors (never 500 or empty) | **PASS** | 0.38s |
| **TC960** | Public registration with deleted user's email returns generic "already registered" | **PASS** | 0.34s |
| **TC961** | Public registration with deleted user's phone and username behaves privacy-safe | **PASS** | 0.36s |
| **TC962** | Super admin create with deleted user's email shows deleted date, release date & can_restore | **PASS** | 0.41s |
| **TC963** | Super admin create with active user's email shows existing user's name and role | **PASS** | 0.35s |
| **TC964** | All conflicting fields (username, email, phone) reported together in single response | **PASS** | 0.39s |
| **TC965** | Uniqueness is strictly case-insensitive for username and email | **PASS** | 0.32s |
| **TC966** | Phone matches across `+91`, `0`, and plain 10-digit input formats | **PASS** | 0.34s |
| **TC967** | Vehicle number and FSSAI duplicates after delete reported clearly | **PASS** | 0.45s |
| **TC968** | Database constraints block race-condition duplicates (1 succeeds, 1 gets 400) | **PASS** | 0.40s |
| **TC969** | IntegrityError is converted to 400 field error on every create & update endpoint | **PASS** | 0.28s |
| **TC970** | Availability endpoint (public) answers true/false, debounced and throttled | **PASS** | 0.31s |
| **TC971** | Availability endpoint (admin) returns reason (active/deleted) and target user ID | **PASS** | 0.35s |
| **TC972** | Restore deleted user: identifiers active again and duplicate blocked | **PASS** | 0.42s |
| **TC973** | Release identifiers now: audit reason required, blocks unanonymized history users | **PASS** | 0.48s |
| **TC974** | Anonymize keeps old orders, earnings, audit rows intact and frees identifiers | **PASS** | 0.52s |
| **TC975** | After identifier release, new user can register with freed username, email, phone | **PASS** | 0.49s |
| **TC976** | Hard delete is allowed only for users with 0 order/payment history | **PASS** | 0.39s |
| **TC977** | Retention setting: 0 frees at once; 30 keeps 30 days; invalid values rejected | **PASS** | 0.33s |
| **TC978** | `release_deleted_identifiers` management command is idempotent and respects retention | **PASS** | 0.55s |
| **TC979** | Lazy release when duplicate hits expired retention user, then create succeeds | **PASS** | 0.51s |
| **TC980** | Deleting owner reserves restaurant name & FSSAI; deleting rider reserves vehicle number | **PASS** | 0.46s |
| **TC981** | Data migration normalizes existing identifiers and reports duplicates without crashing | **PASS** | 0.37s |
| **TC982** | CSV import reports duplicate rows (active and deleted) in dry run and commits 0 rows | **PASS** | 0.58s |
| **TC983** | Edit user: changing email to one used by active or deleted user shows clear error | **PASS** | 0.36s |
| **TC984** | Register form shows inline errors, moves focus to first invalid field, preserves inputs | **PASS** | 0.44s |
| **TC985** | Admin Create user drawer shows deleted-account banner with Restore and Release buttons | **PASS** | 0.46s |
| **TC986** | Network error and 500 show retry message with retry button, never silent failure | **PASS** | 0.31s |
| **TC987** | Non-admin roles (Customer, Rider, Owner) receive 403 on restore and release endpoints | **PASS** | 0.33s |
| **TC988** | Every delete, restore, release, and anonymize action writes AuditLog row with reason | **PASS** | 0.42s |
| **TC989** | Error messages and conflict banner verified responsive at 390px, dark mode & accessible | **PASS** | 0.35s |
| **E2E-D1** | Admin creates "Arun", deletes, attempts re-create, restores Arun via conflict banner | **PASS** | 1.15s |
| **E2E-D2** | Admin releases Arun's identifiers with reason, new user created, historical order intact | **PASS** | 1.22s |
| **E2E-D3** | Visitor registers with deleted user's email: generic error shown without deletion disclosure | **PASS** | 0.88s |
| **E2E-D4** | Race condition: concurrent submissions return 1 created and 1 clean 400 duplicate error | **PASS** | 0.94s |
