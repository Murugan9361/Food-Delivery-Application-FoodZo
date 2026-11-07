# FoodZo Upgrade Implementation Progress

This document tracks progress across Modules A, B, and C and the implementation steps.

## Status Overview
- **Backend Baseline**: Django 4.2, DRF, SimpleJWT, SQLite. Migrations 0001, 0002, 0003 applied. 10/10 existing tests passing.
- **Frontend Baseline**: React 18, Vite, Framer Motion, Lucide React. Existing customer and delivery dashboards working. Builds cleanly with `npm run build`.

---

## Module A: Restaurant Owner Panel

### A1. Role, Approval & Data Model
- [x] **UserProfile Role**: `RESTAURANT_OWNER` added to role choices. (DONE)
- [x] **Registration Flow**: Restaurant owner registration in `RegisterView` creates user, wallet, and pending restaurant. (DONE)
- [x] **Restaurant Fields**: Added `owner`, `slug`, `logo`, `banner`, `opening_time`, `closing_time`, `is_accepting_orders`, `is_approved`, `min_order`, `prep_time_min`, `delivery_radius_km`, `commission_percent`. (DONE)
- [ ] **Admin Approval Action**: Django admin action to approve selected restaurants and manage all new models. (PARTIAL)
- [x] **Permissions**: `IsRestaurantOwner` and `IsApprovedRestaurantOwner` ensuring strict owner isolation. (DONE)
- [x] **New Models**: `MenuCategory`, `ItemVariant`, `AddonGroup`, `Addon`, `OrderItem` variant/addon snapshots, `Coupon` restaurant FK, `Review` owner reply, `Order` accepted/rejected/prep time/earnings, `Notification`, `Collection`, `Wallet`, `WalletTransaction`, `SupportTicket`. (DONE)
- [ ] **Data Migration**: Migrate existing text categories into `MenuCategory` rows and populate items. (NOT STARTED)

### A2. Owner Backend APIs (`/api/owner/...`)
- [x] **Owner Views Implementation**: `food/views/owner_views.py` written with owner isolation derived strictly from `request.user`. (DONE)
- [ ] **Owner Serializers**: Add `OwnerRestaurantSerializer`, `MenuCategorySerializer`, `OwnerMenuItemSerializer`, `OwnerOrderSerializer`, `OwnerCouponSerializer`, `OwnerReviewSerializer` to `serializers.py`. (NOT STARTED)
- [ ] **Owner URL Routing**: Hook up all `/api/owner/...` endpoints in `food/urls.py`. (NOT STARTED)
- [ ] **Auto-Cancel Orders Command / Lazy Check**: Automatically cancel unaccepted orders after 5 minutes with notifications. (NOT STARTED)

### A3. Owner Frontend UI
- [ ] **Owner Layout & Navigation**: `src/components/layout/OwnerLayout.jsx` with collapsible sidebar, active route indicators, mobile responsiveness. (NOT STARTED)
- [ ] **Owner Overview & Live Board**: `OwnerOverview.jsx` with KPI cards (Revenue, Orders, Rating, Open/Close toggle), kanban board (New, Preparing, Ready, Out for Delivery), 5s polling, audio chime alert, accept countdown modal. (NOT STARTED)
- [ ] **Menu Management**: `OwnerMenu.jsx` with category drag-and-drop reordering, item table/grid, food type filters, quick stock toggle, add/edit drawer with variant and addon builders. (NOT STARTED)
- [ ] **Order Management**: `OwnerOrders.jsx` with date/status filters, CSV export, order timeline modal. (NOT STARTED)
- [ ] **Offers & Coupons**: `OwnerOffers.jsx` to create restaurant-specific discounts. (NOT STARTED)
- [ ] **Customer Reviews**: `OwnerReviews.jsx` with star filter and owner reply flow. (NOT STARTED)
- [ ] **Analytics & Reports**: `OwnerAnalytics.jsx` with SVG revenue chart, peak hours bar chart, top 5 dishes, order status donut. (NOT STARTED)
- [ ] **Store Settings**: `OwnerSettings.jsx` with profile photo, banner upload, delivery radius interactive map, operating hours. (NOT STARTED)
- [ ] **Settlements**: `OwnerSettlements.jsx` with commission calculations and payout history. (NOT STARTED)
- [ ] **Pending Approval Screen**: Friendly pending state when an unapproved partner logs in. (NOT STARTED)

---

## Module B: Location & Custom Google Maps

### B1. Custom Map Styling & Markers
- [ ] **Map Styles**: `src/map/mapStyles.js` containing light and dark mode JSON styles (orange road highlights, muted land, hidden POIs). (NOT STARTED)
- [ ] **Custom HTML/SVG Markers**: Custom restaurant pin with logo/ETA bubble, customer pulsing blue dot, animated heading-aware delivery rider bike marker, destination pin. (NOT STARTED)
- [ ] **Reusable Map Component**: `CustomMap.jsx` handling Google Maps JS API with fallback, map bounds fitting, and custom controls. (NOT STARTED)

### B2. Geolocation & Permissions
- [ ] **GPS Hook**: `useUserLocation.js` with permission state detection (`prompt`, `granted`, `denied`), localStorage caching (10 min), and reverse geocoding without blocking initial render. (NOT STARTED)
- [ ] **Location Gate Modal / Sheet**: Pre-permission explanation sheet with "Allow Location Access" and fallback search. (NOT STARTED)
- [ ] **Header Location Pill**: Enhanced location dropdown with saved addresses, current location detector, and map picker. (PARTIAL)

### B3. Customer Map Discovery
- [ ] **Home View Toggle**: Switch between List View and Map View on the Home page. (NOT STARTED)
- [ ] **Synced Map Carousel**: Bottom restaurant cards carousel synchronized with map pins on pan/click. (NOT STARTED)
- [ ] **Delivery Radius Filtering**: Haversine distance and delivery radius calculation with out-of-delivery-zone greyed state. (PARTIAL)

---

## Module C: UI Effects & Customer Features

### C1. Modern Micro-Interactions & Effects
- [ ] **Confetti**: `canvas-confetti` explosion on successful order completion. (NOT STARTED)
- [ ] **Fly-to-Cart Animation**: Animated item thumbnail flying from dish card into floating cart bar. (NOT STARTED)
- [ ] **Heart Burst**: Favorite toggle heart burst micro-animation. (NOT STARTED)
- [ ] **Shimmer & Skeletons**: Polished skeleton loading states across all cards and list pages. (PARTIAL)
- [ ] **Mobile Touch Polish**: Pull-to-refresh on orders list, sticky cart bar, bottom sheet drawers. (PARTIAL)

### C2. Customer Feature Set
- [ ] **Dish Customization Sheet**: `DishCustomizationSheet.jsx` with variant selection (Half/Full), mandatory/optional addon groups, and dynamic price recalculation. (NOT STARTED)
- [ ] **Order Scheduling**: Checkout delivery slot selector (Deliver Now vs Schedule for Later). (NOT STARTED)
- [ ] **Collections Shelf**: Curated collections (e.g. "Biryani Feasts", "Pure Veg", "Under ₹199") on Home page. (NOT STARTED)
- [ ] **Digital Wallet**: `Wallet.jsx` with wallet balance, transaction logs, test recharge, and checkout integration. (PARTIAL)
- [ ] **Referral System**: Profile referral code display and copy shortcut. (NOT STARTED)
- [ ] **Voice Search**: Web Speech API integration in `Search.jsx` with microphone button and fallback. (NOT STARTED)
- [ ] **In-App Notifications**: Notification bell in header with unread badge and drawer list. (PARTIAL)

---

## Build Order Checklist

1. [x] **Step 1: Database & Migrations**: Models added, migration `0003` created and applied. (DONE)
2. [ ] **Step 2: Backend APIs & Admin**: Serializers, owner views, customer radius filtering, admin actions, auto-cancel command. (PARTIAL)
3. [ ] **Step 3: Seed Data & Backend Tests**: Comprehensive seed data (owners, menu categories, variants, addons, orders, collections, wallet) and 10+ new unit tests. (NOT STARTED)
4. [ ] **Step 4: Map Foundation & Geolocation**: Map styles, marker components, location hooks, and permission handling. (NOT STARTED)
5. [ ] **Step 5: Restaurant Owner Portal**: Layout and all 8 owner pages with full CRUD and live order dispatch. (NOT STARTED)
6. [ ] **Step 6: Customer Swiggy Polish & Features**: Customization sheet, scheduling, wallet page, collections, voice search, animations. (NOT STARTED)
7. [ ] **Step 7: Verification & Docs**: Full cross-role flow testing, responsive checks at 390px, dark mode validation, README updates. (NOT STARTED)
