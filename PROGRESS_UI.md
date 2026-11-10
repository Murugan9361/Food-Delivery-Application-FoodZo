# Comprehensive Upgrade Audit: Email, Registration, SuperAdmin CRUD, and UI Test Suite (PROGRESS_UI.md)

## Status Summary
- **Audit Date**: 2026-11-10
- **Scope**:
  - PART A: SMTP Email System and OTP Verification (TC626–TC655)
  - PART B: Multi-Layer Registration Validation (Client & Server) (TC593–TC625)
  - PART C: Complete Super Admin CRUD for All 16 Entities (TC656–TC690)
  - PART D: UI, Functional, and E2E Test Suite (TC691–TC715, E2E-U1–E2E-U5)
- **Roles**: Canonical Four Roles (`CUSTOMER`, `RESTAURANT_OWNER`, `RIDER`, `SUPER_ADMIN`).

---

## 1. PART A: SMTP Email and OTP Verification
| Feature / Requirement | Status | Notes |
| :--- | :---: | :--- |
| SMTP Configuration in settings (`EMAIL_BACKEND`, host, port, credentials, TLS/SSL, timeout=10, `SITE_URL`) | MISSING | Needs environment loader, startup validator, and warning on missing configuration |
| `EmailLog` Model (to, template, subject, status, attempts, error, related_order, timestamps) | MISSING | Model needed; ensure plain passwords and OTP codes are strictly masked |
| Non-blocking async email sender with background thread & `transaction.on_commit` | MISSING | Background delivery mechanism needed so SMTP failures never block user actions |
| Email retry mechanism (up to 3 retries with backoff) & `send_queued_emails` management command | MISSING | Management command and exponential backoff retry loop needed |
| Responsive HTML email templates with plain-text fallback (Navy #0B2A5B, Gold #FFC400) | MISSING | Templates needed in `backend/food/templates/emails/` |
| Email events: Verification OTP, Reset OTP, Welcome, Order Placed, New Order, Order Accepted, Rider Assigned, Out for Delivery (with delivery OTP for customer only), Delivered (receipt/invoice), Cancelled/Rejected, Rider Reassigned, Approval/Suspension, Payout/Deposit notices | MISSING | Event hooks and template bindings needed across order lifecycle and auth |
| User notification preferences & unsubscribe link for non-security mail | MISSING | Field on `UserProfile` + preference toggle and secure unsubscribe endpoint |
| SuperAdmin SMTP Status Card on Settings (masked credentials, TLS status, test email button) | MISSING | Settings UI card and `POST /api/superadmin/send-test-email/` endpoint |
| SuperAdmin Email Logs Page (filter by status, template, date; resend failed mail) | MISSING | Log viewer page in Super Admin portal |
| Registration Email OTP (6-digit secrets OTP, HMAC hash, 10-min expiry, 5-attempt lock for 15 mins) | MISSING | Auth views and hashing utilities needed |
| OTP resend cooldown (60s) & hourly limits (max 5/hr per email & IP) | MISSING | Redis/Cache or DB rate tracking needed |
| Endpoints: `POST auth/verify-email/`, `POST auth/resend-otp/`, `POST auth/forgot-password/`, `POST auth/reset-password/` | MISSING | Verification and password reset pipeline |
| Login blocked for unverified users with prompt & resend button | MISSING | Auth check in login and client login UI |
| Password reset invalidates existing sessions/JWT tokens | MISSING | Session/token rotation on password change |
| Delivery OTP emailed to customer upon `OUT_FOR_DELIVERY` (never to rider/owner/admin) | MISSING | Trigger in order dispatch / status change |
| Client 6-box OTP input component (auto-focus, paste, backspace, countdown) | MISSING | Reusable `OtpInput.jsx` UI component |

---

## 2. PART B: Multi-Layer Registration Validation
| Feature / Requirement | Status | Notes |
| :--- | :---: | :--- |
| Full name validation (2-60 chars, letters, spaces, dots, hyphens only) | MISSING | Client and server regex validation |
| Username rules (3-30 chars, starts with letter, [A-Za-z0-9_], case-insensitive unique) | PARTIAL | Basic uniqueness exists; needs start letter, regex, and case-insensitive check |
| Reserved usernames blocked (`admin`, `root`, `support`, `superadmin`, `system`) | MISSING | Reserved list validator and admin CRUD for reserved names |
| Email format, normalization to lowercase, max 254 chars, case-insensitive unique | PARTIAL | Basic email field exists; needs lowercase normalization & strict regex |
| Disposable email domains blocklist | MISSING | Disposable domains list file, validator, and super admin management |
| Phone validation (Indian mobile, 10 digits starting 6-9, normalizes `+91XXXXXXXXXX`, unique) | PARTIAL | Length check exists; needs strict Indian mobile regex & normalization |
| Password policy (min 8, upper, lower, digit, special, no common, not similar, no repeats) | PARTIAL | Min length 6 currently; needs full strong password validator & zxcvbn/strength meter |
| Password strength meter, show/hide toggle, confirm password match | PARTIAL | Basic input exists; needs strength meter & confirmation |
| Terms & privacy checkbox, honeypot field, 5/hr per IP registration throttle | MISSING | Honeypot input and DRF rate throttle needed |
| Debounced (400ms) availability check endpoint (`/api/auth/check-availability/`) | MISSING | Dedicated endpoint for instant username & email validation |
| Sanitize text fields (strip HTML tags, control chars, trim whitespace; reject emoji in username) | MISSING | Input sanitization middleware/validator |
| Customer role fields: DOB (age 13+), default address with 6-digit PIN code, lat/lng | MISSING | Customer onboarding fields |
| Rider role fields: DOB (age 18+), vehicle type & number (TN09AB1234), licence, emergency contact != own, photo URL | PARTIAL | Some fields in `RiderProfile`; needs registration integration and format checks |
| Restaurant Owner fields: name (2-80), cuisines, address, PIN code, India lat/lng bounds, FSSAI (14 digits), optional GSTIN, opening/closing times, logo & banner URLs | PARTIAL | Basic name/address exist; needs FSSAI, GSTIN, India bounds, hours validation |
| Owner & Rider accounts set to PENDING until SuperAdmin approves | DONE | Implemented in database models; needs registration hook |
| Client form UX: inline field errors, focus to first invalid, loading state, keep values after error, accessibility | PARTIAL | Basic form exists; needs field-level error mapping, focus management, and ARIA tags |

---

## 3. PART C: Super Admin CRUD for All 16 Entities (`/superadmin/*`)
| Entity | Status | Notes |
| :--- | :---: | :--- |
| Standard CRUD features (search, filters, sort, pagination 20/page, column visibility, bulk actions, CSV export, CSV import preview) | PARTIAL | Some pages exist; need standardization across all 16 entities |
| Soft Delete (`is_deleted`, `deleted_at`, `deleted_by`) with Trash view and Restore | MISSING | Models need soft-delete mixin/fields; trash tab & restore endpoints needed |
| Hard delete protection (never hard delete orders, payments, earnings, audit logs) | PARTIAL | Existing models lack explicit deletion guard |
| AuditLog row on every create/update/delete/bulk with reason and before/after snapshot | PARTIAL | `AuditLog` exists; needs before/after JSON diff and destructive action reason requirement |
| Optimistic concurrency (409 Conflict on stale updates) | MISSING | `version` or `updated_at` check on updates |
| 1. Users CRUD (all roles, password reset, deactivate/reactivate, force verify, unlock OTP, no impersonation) | PARTIAL | Basic list/create exists; needs OTP unlock, force verify, and trash view |
| 2. Restaurants & Owners (approval, commission, operating hours, coordinates, force open/close) | PARTIAL | Endpoints exist; needs soft delete, trash, and CSV import |
| 3. Menu CRUD (categories, items with pasted image URL, variants, add-on groups, bulk availability & price % change, duplicate, reorder) | PARTIAL | Basic item list exists; needs variants, add-on groups, bulk price change, duplicate, reorder |
| 4. Riders CRUD (profile, document URLs, vehicle, approval, availability, force offline, cash deposits, incentives) | PARTIAL | Endpoints exist; needs documents viewer, soft delete, and CSV export |
| 5. Customers CRUD (profile, addresses, wallet adjustment +/- with reason, block/unblock) | PARTIAL | Block/unblock exists; needs wallet credit/debit with reason, soft delete |
| 6. Orders CRUD (view, edit address/instructions before PICKED_UP, cancel with refund, force status, reassign rider, internal notes) | PARTIAL | Most endpoints exist; needs address edit before pickup and internal notes |
| 7. Coupons & Offers CRUD (platform & restaurant coupons, activate/pause, usage report) | PARTIAL | Basic coupon exists; needs usage analytics and soft delete |
| 8. Banners & Collections CRUD (create, order, schedule start/end, enable/disable) | MISSING | Model and endpoints needed |
| 9. Reviews CRUD (hide, restore, soft delete abusive, platform reply) | PARTIAL | Hide/restore exists; needs platform reply and soft delete |
| 10. Support Tickets CRUD (assign, change status, reply, close, internal notes) | PARTIAL | Basic ticket views exist; needs assign and internal notes |
| 11. Announcements (create, schedule, audience, expire; in-app notification & email) | PARTIAL | Basic model exists; needs email broadcast and scheduling |
| 12. Platform Settings (fees, tax, commission, dispatch radii, OTP & security values, maintenance mode) | PARTIAL | Endpoints exist; needs maintenance mode flag and full validation |
| 13. Incentive Plans, rain/peak surge toggles, cashback rules | PARTIAL | Models exist; needs complete CRUD in admin panel |
| 14. Email Templates (edit subject/body variables with preview, restore default) & Email Logs | MISSING | Model, endpoints, and admin UI needed |
| 15. Payouts & Settlements (generate, edit status, mark paid with reference, export) | PARTIAL | Payout generation exists; needs manual reference and CSV export |
| 16. Disposable Email Domains & Reserved Usernames CRUD | MISSING | Models and management endpoints needed |
| Safety: Last superadmin cannot be deleted/demoted; no self-delete; transactional CSV imports; 60/min write throttle | PARTIAL | Delete admin view exists; needs strict last-admin guard and write throttle |

---

## 4. PART D: Automated Test Suite (TC593–TC715, E2E-U1–E2E-U5)
| Test Range | Category | Status | Notes |
| :--- | :--- | :---: | :--- |
| TC593–TC625 | Registration Validation Tests (Client & Server) | MISSING | 33 test cases covering format, rules, sanitization, accessibility |
| TC626–TC640 | Email OTP Verification Tests | MISSING | 15 test cases covering hashing, expiry, locks, resend cooldown, security |
| TC641–TC655 | SMTP and Order Emails Tests | MISSING | 15 test cases covering templates, triggers, retries, and capture |
| TC656–TC690 | Super Admin CRUD Tests | MISSING | 35 test cases covering all 16 entities, soft delete, audit, concurrency, CSV |
| TC691–TC710 | UI Tests (Playwright @ 390px, 768px, 1280px; light/dark, axe a11y) | MISSING | 20 UI & accessibility test cases |
| TC711–TC715 | Functional Regression Tests | MISSING | 5 regression tests for all core flows |
| E2E-U1–E2E-U5 | End-to-End Playwright Scenarios | MISSING | 5 multi-role lifecycle scenarios |

---

## Execution Plan & Order of Implementation
1. **Part A: SMTP Email System & OTP Verification**
   - Config in `settings.py`, `.env.example`, `EmailLog` model, async sending service, templates, OTP hashing utilities, and auth endpoints.
2. **Part B: Strong Multi-Layer Registration Validation**
   - Disposable email blocklist, reserved usernames, validators, availability check endpoint, enhanced serializers, and frontend `Register.jsx` with `OtpInput.jsx`.
3. **Part C: Super Admin CRUD for All Entities**
   - Soft-delete mixin, models (`Banner`, `EmailTemplate`, `DisposableDomain`, `ReservedUsername`), audit snapshots, optimistic concurrency, and SuperAdmin endpoints/UI.
4. **Part D: Test Suites Execution & Fixes**
   - Implement APITestCases (`test_registration_validation.py`, `test_email_otp.py`, `test_smtp_order_emails.py`, `test_superadmin_crud.py`).
   - Run tests, fix all root causes, and achieve 100% green pass.
   - Run Playwright UI tests and generate `UI_REPORT.md` and `TEST_REPORT.md`.
