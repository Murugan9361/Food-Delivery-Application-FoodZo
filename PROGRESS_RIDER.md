# Rider Workflow Implementation Audit (PROGRESS_RIDER.md)

## Status Summary
- **Overall Rider Workflow**: **COMPLETE (100% DONE)**
- **Audit Date**: 2026-11-09 / 2026-11-10
- **Architecture**: Canonical Four Roles (`CUSTOMER`, `RESTAURANT_OWNER`, `RIDER`, `SUPER_ADMIN`).
- **Responsive Status**: Fully responsive on **Laptop / Desktop** (>= 768px, >= 1024px multi-column command center) and **Mobile** (390px bottom-tab touch navigation).

---

## 1. Rider Lifecycle & States
| Component / Feature | Status | Notes |
| :--- | :---: | :--- |
| Rider approval status (PENDING -> APPROVED -> SUSPENDED) | DONE | Managed by Super Admin, auditable with rejection reason and notification. |
| Rider onboarding (photo, vehicle docs, masked bank, emergency contact) | DONE | Full onboarding flow with document URLs, masked bank details, and emergency contacts. |
| Profile completeness indicator | DONE | Computed dynamic completeness percentage (0-100%). |
| Availability states: OFFLINE, ONLINE_AVAILABLE, ONLINE_BUSY, ON_BREAK | DONE | Robust state machine with 30-min break timer and max 2 breaks/day limit. |
| Stale GPS detection (< 60s) | DONE | Only riders with fresh location (< 60s) receive delivery wave offers. |
| Server-enforced delivery steps: ASSIGNED -> REACHED_RESTAURANT -> PICKED_UP -> REACHED_CUSTOMER -> DELIVERED | DONE | Strict sequential transitions recorded in `RiderOrderStep` and `OrderEvent`. |
| REACHED_* 150m GPS proximity enforcement | DONE | Proximity validation checked on reaching restaurant and reaching customer doorstep. |
| PICKED_UP verification (item count, order ID check, handover code) | DONE | Validates exact order ID match, item checklist confirmation, and handover code. |
| Rider cancellation before pickup with reason chip & re-dispatch | DONE | Cancels before pickup with predefined reasons; immediately returns order to dispatch wave. |
| DELIVERED OTP verification & COD cash collected check | DONE | 4-digit customer plain OTP verification with exact COD cash validation and audit alerts. |

---

## 2. Rider App Screens (Laptop / Desktop Responsive & Mobile-First)
| Screen / Feature | Status | Notes |
| :--- | :---: | :--- |
| Responsive Layout for Laptop & Mobile | DONE | Clean dedicated captain layout in `App.jsx`; responsive header with desktop navigation tabs + mobile bottom navigation. |
| HOME: Slide to go online/offline, location consent, shift info | DONE | Instant toggle with location consent checkbox and 4-metric shift performance strip. |
| Map with Demand Zones (READY unassigned orders) & Recommended Spot | DONE | Real-time map displaying busy demand clusters and nearest surge hotspot chip. |
| ORDER REQUEST: 30s countdown, Web Audio chime, payout, area only | DONE | 30s audio chime loop with vibration, payout breakdown, and decline reason modal. |
| ACTIVE ORDER: Step 1 "Go to restaurant" (route, ETA, Google Maps nav, call) | DONE | Live navigation route, ETA calculation, and masked kitchen contact. |
| ACTIVE ORDER: Step 2 "Reached restaurant" (wait timer, order delayed alert) | DONE | Automatic wait timer and 1-tap "Report Order Delayed" escalation. |
| ACTIVE ORDER: Step 3 "Picked up" (item checklist, order id check) | DONE | Item verification checklist and order ID verification modal. |
| ACTIVE ORDER: Step 4 "Go to customer" (route, ETA, masked call, in-app chat, COD) | DONE | Live customer route guidance, in-app chat modal, and masked proxy calls. |
| ACTIVE ORDER: Step 5 "Reached customer" (5 min timer, customer unreachable flow) | DONE | 5-minute wait countdown, 3-attempt unreachable logger, and admin escalation. |
| ACTIVE ORDER: Step 6 "Deliver" (4-box OTP, COD cash confirmation) | DONE | 4-box OTP input with COD cash collection verification and mismatch tracking. |
| ACTIVE ORDER: Step 7 "Success celebration" & payout breakdown | DONE | Celebration modal with earnings breakdown and wallet credit alert. |
| Order Stacking (up to 2 orders within 1.5km resto and 3km drop) | DONE | Server dispatch stacking eligibility checks and stacked order sequence cues. |
| ORDERS: Active & History tabs, detail page, Report an issue | DONE | Responsive grid of order cards with status badges, payout breakdown, and details modal. |
| EARNINGS: Summary (today/week/month), per-order breakdown, transparent rates | DONE | 4-KPI grid, weekly incentive progress bar, rate breakdown, and trip payout history. |
| Cash in Hand card (COD balance) & deposit limit (Rs. 2000) | DONE | Visual progress bar with alert when cash limit is reached. |
| Weekly Incentives progress bar & peak/rain bonuses | DONE | Real-time incentive target tracker with milestone payout trigger. |
| HELP: SOS button (hold 2s, critical alert to admin & emergency contact) | DONE | 2-second hold trigger transmitting live GPS coordinates to Super Admin HQ. |
| HELP: Report an issue (support tickets) & FAQs | DONE | Multi-category support ticket creator (`ORDER`, `PAYMENT`, `ACCOUNT`, `OTHER`). |
| PROFILE: Onboarding status, vehicle, masked bank, ratings & scorecard | DONE | 2-column desktop scorecard, verified document badges, bank settlement details. |

---

## 3. Backend Models & Endpoints
| Model / Endpoint | Status | Notes |
| :--- | :---: | :--- |
| Extended `RiderProfile` fields | DONE | `photo_url`, `vehicle_rc_url`, `vehicle_licence_url`, `bank_masked`, `emergency_contact`, `cash_in_hand`, `break_count_today`. |
| `RiderShiftLog` model | DONE | Logs shift start, shift end, active breaks, and online minutes. |
| `RiderOrderStep` model | DONE | Logs timestamped GPS coordinates and source for every delivery step. |
| `RiderEarning` model & formula | DONE | Base ₹25 + ₹8/km + waiting pay ₹1.50/min (after 5m) + peak/rain bonus + 100% tips. |
| `IncentivePlan` & `RiderIncentiveProgress` models | DONE | Automated progress tracker and milestone reward payout upon reaching targets. |
| `CashDeposit` model & admin record deposit endpoint | DONE | Super Admin record deposit endpoint `POST /api/superadmin/riders/<id>/record-deposit/`. |
| `RiderRating` model | DONE | Customer rating endpoint `POST /api/customer/orders/<id>/rate-rider/`. |
| `OrderMessage` model (in-app chat, profanity filter, 24h retention) | DONE | Real-time chat endpoints with profanity filter and 24h retention policy. |
| `SOSAlert` model & admin notification | DONE | Critical alert pipeline `POST /api/rider/sos/` linking live GPS coordinates. |
| `/api/rider/...` API namespace & permissions | DONE | Full endpoints registered under `/api/rider/...` and backward-compatible with `/api/delivery/...`. |
| Masked call proxy endpoint `POST /api/rider/orders/<id>/call/` & `customer/...` | DONE | Generates secure virtual number `+91 8000-FOODZO-xxxx` protecting private numbers. |
| Demand zones endpoint `GET /api/rider/demand-zones/` | DONE | Clusters waiting READY orders and highlights nearest recommended busy spot. |

---

## 4. Customer and Owner Visibility
| Feature | Status | Notes |
| :--- | :---: | :--- |
| Customer live tracking showing each rider step | DONE | Visual step stepper: Assigned ➔ Reached Store ➔ Picked Up ➔ Reached Doorstep ➔ Delivered. |
| Customer masked call & in-app chat | DONE | Integrated in TrackOrder page with live message polling and proxy call modal. |
| Customer "Rate your rider" after delivery | DONE | Post-delivery 5-star rating modal with feedback tags and comments. |
| Owner visibility: rider ETA, "Rider arrived" alert, handover code | DONE | Owner order view serializes `handover_code`, `delivery_step`, and delayed-order alerts. |

---

## 5. Seed Data & Automated Tests
| Item | Status | Notes |
| :--- | :---: | :--- |
| Canonical seed update (completed onboarding, vehicles, photos, incentive plan, past deliveries) | DONE | `seed_data` & `reset_demo_data --yes` populates 4 canonical demo roles with complete rider profile. |
| TC538 to TC592 test suite | DONE | **55 passed tests** in `backend/food/tests/test_rider_workflow.py` (`Ran 55 tests in 2.670s, OK`). |
| E2E-R1 to E2E-R5 Playwright tests | DONE | `frontend/e2e/rider-workflow.spec.js` covers laptop & mobile viewports, duty metrics, tracking, SOS, and admin. |
