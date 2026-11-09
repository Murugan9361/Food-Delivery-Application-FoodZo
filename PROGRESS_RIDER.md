# Rider Workflow Implementation Audit (PROGRESS_RIDER.md)

## Status Summary
- **Overall Rider Workflow**: In Progress
- **Audit Date**: 2026-11-09
- **Architecture**: Four roles (`CUSTOMER`, `RESTAURANT_OWNER`, `RIDER`, `SUPER_ADMIN`).

---

## 1. Rider Lifecycle & States
| Component / Feature | Status | Notes |
| :--- | :---: | :--- |
| Rider approval status (PENDING -> APPROVED -> SUSPENDED) | PARTIAL | `RiderProfile.approval_status` exists; needs superadmin reason tracking and audit log |
| Rider onboarding (photo, vehicle docs, masked bank, emergency contact) | MISSING | Model fields and `POST /api/rider/onboarding/documents/` required |
| Profile completeness indicator | MISSING | Computed percentage based on profile and document completion |
| Availability states: OFFLINE, ONLINE_AVAILABLE, ONLINE_BUSY, ON_BREAK | PARTIAL | Basic `is_online` boolean exists; need full state machine and break counter (30 min limit, 2/day) |
| Stale GPS detection (< 60s) | PARTIAL | Computed in superadmin overview; needs strict integration into dispatch |
| Server-enforced delivery steps (OrderEvent with lat/lng): ASSIGNED -> REACHED_RESTAURANT -> PICKED_UP -> REACHED_CUSTOMER -> DELIVERED | MISSING | Current implementation only transitions READY -> OUT_FOR_DELIVERY -> DELIVERED |
| REACHED_* 150m GPS proximity enforcement (or manual approximate) | PARTIAL | Proximity check only exists on deliver; needs reached-restaurant & reached-customer |
| PICKED_UP verification (item count, order ID check, handover code) | MISSING | Needs validation endpoint `POST /api/rider/orders/<id>/picked-up/` |
| Rider cancellation before pickup with reason chip & re-dispatch | PARTIAL | Exists at `/api/delivery/orders/<pk>/cancel/`, needs reason validation & full event logging |
| DELIVERED OTP verification & COD cash collected check | PARTIAL | OTP exists; COD cash collected confirmation and mismatch alert needed |

---

## 2. Rider App Screens (Mobile First, 390px, Dark Mode)
| Screen / Feature | Status | Notes |
| :--- | :---: | :--- |
| Bottom Navigation (Home, Orders, Earnings, Help, Profile) | MISSING | Single page `DeliveryDashboard.jsx` needs complete modern partner app redesign |
| HOME: Slide to go online/offline, location consent, shift info | MISSING | Needs intuitive Swiggy/Zomato style slide switch and status strip |
| Map with Demand Zones (READY unassigned orders) & Recommended Spot | MISSING | Needs server demand zones calculation and map visualization |
| ORDER REQUEST: Full-screen modal, 30s ring countdown, chime, payout, area only | MISSING | Needs rich request popup with decline reasons and auto-expiry |
| ACTIVE ORDER: Step 1 "Go to restaurant" (route, ETA, Google Maps nav, call) | MISSING | Step-by-step navigation UI |
| ACTIVE ORDER: Step 2 "Reached restaurant" (wait timer, order delayed alert) | MISSING | Wait timer and delayed order escalation |
| ACTIVE ORDER: Step 3 "Picked up" (item checklist, order id check) | MISSING | Checklist modal / verification sheet |
| ACTIVE ORDER: Step 4 "Go to customer" (route, ETA, masked call, in-app chat, COD) | MISSING | Masked communication & route guidance |
| ACTIVE ORDER: Step 5 "Reached customer" (5 min timer, customer unreachable flow) | MISSING | Unreachable protocol & escalation to admin |
| ACTIVE ORDER: Step 6 "Deliver" (4-box OTP, COD cash confirmation) | PARTIAL | Basic OTP modal exists; needs cash mismatch warning and 4-box pin input |
| ACTIVE ORDER: Step 7 "Success celebration" & payout breakdown | PARTIAL | Basic celebration modal exists; needs payout breakdown card |
| Order Stacking (up to 2 orders within 1.5km resto and 3km drop) | MISSING | Dispatch and UI sequence for stacked orders |
| ORDERS: Active & History tabs, detail page, Report an issue | PARTIAL | Basic history list exists; needs modern detail sheet and issue reporting |
| EARNINGS: Summary (today/week/month), per-order breakdown, SVG chart | PARTIAL | Basic earnings exist; needs full formula breakdown and chart |
| Cash in Hand card (COD balance) & deposit limit (Rs. 2000) | MISSING | Balance tracking and COD block when limit reached |
| Weekly Incentives progress bar & peak/rain bonuses | MISSING | Milestone rewards visualization |
| HELP: SOS button (hold 2s, critical alert to admin & emergency contact) | MISSING | Instant safety SOS pipeline |
| HELP: Report an issue (support tickets) & FAQs | MISSING | Ticket creation flow |
| PROFILE: Onboarding status, vehicle, masked bank, ratings & scorecard | MISSING | Full profile and performance dashboard |

---

## 3. Backend Models & Endpoints
| Model / Endpoint | Status | Notes |
| :--- | :---: | :--- |
| Extended `RiderProfile` fields | MISSING | Need photo, vehicle docs, masked bank, emergency contact, cash in hand, break fields |
| `RiderShiftLog` model | MISSING | Online sessions logging |
| `RiderOrderStep` model | MISSING | Timestamped lat/lng events per delivery step |
| `RiderEarning` model & formula | MISSING | Base Rs.25 + Rs.8/km + waiting + peak + rain + 100% tip |
| `IncentivePlan` & `RiderIncentiveProgress` models | MISSING | Weekly bonus targets |
| `CashDeposit` model & admin record deposit endpoint | MISSING | COD settlements |
| `RiderRating` model | MISSING | Customer rating & reviews for rider |
| `OrderMessage` model (in-app chat, profanity filter, 24h retention) | MISSING | In-app customer-rider chat |
| `SOSAlert` model & admin notification | MISSING | Emergency alert pipeline |
| `/api/rider/...` API namespace & permissions | MISSING | Currently `/api/delivery/...`; will support both `/api/rider/...` and `/api/delivery/...` |
| Masked call proxy endpoint `POST orders/<id>/call/` | MISSING | Virtual proxy number generator and logging |
| Demand zones endpoint `GET demand-zones/` | MISSING | Heatmap / cluster calculation of pending orders |

---

## 4. Customer and Owner Visibility
| Feature | Status | Notes |
| :--- | :---: | :--- |
| Customer live tracking showing each rider step | PARTIAL | Customer tracking exists; needs detailed step stepper (Assigned, Reached, Picked, Arriving, Reached) |
| Customer masked call & in-app chat | MISSING | Communication widgets on track order page |
| Customer "Rate your rider" after delivery | MISSING | Rating modal post-delivery |
| Owner visibility: rider ETA, "Rider arrived" alert, handover code | PARTIAL | Basic notification exists; needs handover code display and delayed order ack |

---

## 5. Seed Data & Automated Tests
| Item | Status | Notes |
| :--- | :---: | :--- |
| Canonical seed update (completed onboarding, vehicles, photos, incentive plan, past deliveries) | PARTIAL | Riders 1-3 exist; need onboarding data, active incentive plan, and 5 past deliveries |
| TC538 to TC592 test suite | MISSING | 55 comprehensive test cases covering onboarding, status, offers, steps, earnings, safety |
| E2E-R1 to E2E-R5 Playwright tests | MISSING | Complete end-to-end multi-role tests |
