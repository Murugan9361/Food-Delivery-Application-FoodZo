# FoodZo Upgrade Implementation Progress

This document tracks progress across Modules A, B, and C and the implementation steps.

## Status Overview
- **Backend Baseline**: Django 4.2, DRF, SimpleJWT, SQLite. Migrations 0001, 0002, 0003, 0004 applied. **20/20 unit tests passing**.
- **Frontend Baseline**: React 18, Vite, Framer Motion, Lucide React. Customer, Delivery, and Restaurant Owner portals complete. **Clean production build with `npm run build`**.

---

## Module A: Restaurant Owner Panel

### A1. Role, Approval & Data Model
- [x] **UserProfile Role**: `RESTAURANT_OWNER` added to role choices. (DONE)
- [x] **Registration Flow**: Restaurant owner registration in `RegisterView` creates user, wallet, and pending restaurant. (DONE)
- [x] **Restaurant Fields**: Added `owner`, `slug`, `logo`, `banner`, `opening_time`, `closing_time`, `is_accepting_orders`, `is_approved`, `min_order`, `prep_time_min`, `delivery_radius_km`, `commission_percent`. (DONE)
- [x] **Admin Approval Action**: Django admin actions `approve_restaurants` and `suspend_restaurants` with inlines for categories, variants, and addons. (DONE)
- [x] **Permissions**: `IsRestaurantOwner` and `IsApprovedRestaurantOwner` ensuring strict owner isolation. (DONE)
- [x] **New Models**: `MenuCategory`, `ItemVariant`, `AddonGroup`, `Addon`, `OrderItem` variant/addon snapshots, `Coupon` restaurant FK, `Review` owner reply, `Order` accepted/rejected/prep time/earnings, `Notification`, `Collection`, `Wallet`, `WalletTransaction`, `SupportTicket`. (DONE)
- [x] **Data Migration**: Migration `0004_populate_menu_categories` populated all menu categories and linked menu items. (DONE)

### A2. Owner Backend APIs (`/api/owner/...`)
- [x] **Owner Views Implementation**: `food/views/owner_views.py` written with owner isolation derived strictly from `request.user`. (DONE)
- [x] **Owner Serializers**: All owner serializers defined in `serializers.py`. (DONE)
- [x] **Owner URL Routing**: Hooked up all 18 `/api/owner/...` endpoints in `food/urls.py`. (DONE)
- [x] **Auto-Cancel Orders Command & Lazy Check**: Automated check in views and `auto_cancel_orders` management command to cancel unaccepted orders after 5 minutes with notifications and wallet refunds. (DONE)

### A3. Owner Frontend UI
- [x] **Owner Layout & Navigation**: `src/components/layout/OwnerLayout.jsx` with collapsible sidebar, active route indicators, mobile responsiveness. (DONE)
- [x] **Owner Overview & Live Board**: `OwnerOverview.jsx` with KPI cards, kanban board (New, Preparing, Ready, With Rider), 5s polling, Web Audio chime alert, accept countdown modal. (DONE)
- [x] **Menu Management**: `OwnerMenu.jsx` with category creation, item grid, food type filters (Veg/Non-Veg/Egg), quick stock toggle, add/edit drawer with variant and addon builders. (DONE)
- [x] **Order Management**: `OwnerOrders.jsx` with date/status filters, CSV export, order breakdown modal. (DONE)
- [x] **Offers & Coupons**: `OwnerOffers.jsx` to create restaurant-specific discounts. (DONE)
- [x] **Customer Reviews**: `OwnerReviews.jsx` with star filter and owner reply flow. (DONE)
- [x] **Analytics & Reports**: `OwnerAnalytics.jsx` with daily revenue bar chart, peak hours distribution, top 5 dishes, volume metrics. (DONE)
- [x] **Store Settings**: `OwnerSettings.jsx` with profile photo, banner upload, operating hours, and interactive delivery radius slider with map. (DONE)
- [x] **Settlements**: `OwnerSettlements.jsx` with commission calculations, daily breakdowns, and payout history. (DONE)
- [x] **Pending Approval Screen**: `OwnerPending.jsx` friendly pending state when an unapproved partner logs in. (DONE)

---

## Module B: Location & Custom Google Maps

### B1. Custom Map Styling & Markers
- [x] **Map Styles**: `src/map/mapStyles.js` containing light and dark mode JSON styles (orange road highlights, muted land, hidden POIs). (DONE)
- [x] **Custom HTML/SVG Markers**: Custom restaurant pin with logo/ETA bubble (`RestaurantPin`), customer pulsing blue dot (`CustomerPin`), animated heading-aware delivery rider bike marker (`RiderPin`), destination pin (`DestinationPin`). (DONE)
- [x] **Reusable Map Component**: `CustomMap.jsx` handling Google Maps JS API with graceful fallback, map bounds fitting, and custom controls. (DONE)

### B2. Geolocation & Permissions
- [x] **GPS Hook**: `useUserLocation.js` with permission state detection (`prompt`, `granted`, `denied`), localStorage caching (10 min), and zero blocking of initial page render. (DONE)
- [x] **Location Gate Modal / Sheet**: `LocationGate.jsx` pre-permission explanation sheet with "Use My Current Location" and fallback to manual search. (DONE)
- [x] **Header Location Pill**: Enhanced location dropdown with saved addresses, current GPS detector, and map picker. (DONE)

### B3. Customer Map Discovery
- [x] **Home View Toggle**: Seamless switch between List View and Map View on the Home page. (DONE)
- [x] **Synced Map Carousel**: Bottom restaurant cards carousel synchronized with map pins on pan/click with scroll snap. (DONE)
- [x] **Delivery Radius Filtering**: Haversine distance and delivery radius calculation with out-of-delivery-zone rejection and serviceability flags. (DONE)

---

## Module C: UI Effects & Customer Features

### C1. Modern Micro-Interactions & Effects
- [x] **Confetti**: Celebratory zero-dependency canvas confetti explosion on successful order completion (`triggerConfetti`). (DONE)
- [x] **Heart Burst & Hover States**: Favorite toggle micro-animation and card lifts. (DONE)
- [x] **Shimmer & Skeletons**: Polished skeleton loading states across all cards and list pages. (DONE)
- [x] **Mobile Touch Polish**: Pull-to-refresh on orders list, sticky cart bar, bottom navigation with badge. (DONE)

### C2. Customer Feature Set
- [x] **Dish Customization Sheet**: `DishCustomizationSheet.jsx` with variant selection (Half/Full), mandatory/optional addon groups, and dynamic price recalculation. (DONE)
- [x] **Order Scheduling**: Checkout delivery slot selector (Deliver Now vs Schedule for Later). (DONE)
- [x] **Collections Shelf**: Curated collections (e.g. "Biryani Feasts", "Pure Veg Delights", "Top Rated in Town") on Home page. (DONE)
- [x] **Digital Wallet**: `Wallet.jsx` with wallet balance, transaction logs, test recharge, and checkout integration with auto-refund on cancellation. (DONE)
- [x] **Referral System**: Profile referral code display and copy shortcut. (DONE)
- [x] **Voice Search**: Web Speech API integration in `Search.jsx` with microphone button and fallback. (DONE)
- [x] **In-App Notifications**: Notification bell in header with unread badge and drawer list. (DONE)

---

## Build Order Checklist

1. [x] **Step 1: Database & Migrations**: Models added, migration `0003` and `0004` applied. (DONE)
2. [x] **Step 2: Backend APIs & Admin**: Serializers, owner views, customer radius filtering, admin actions, auto-cancel command. (DONE)
3. [x] **Step 3: Seed Data & Backend Tests**: Comprehensive seed data & 20 unit tests (10 original + 10 new, all passing). (DONE)
4. [x] **Step 4: Map Foundation & Geolocation**: Map styles, marker components, location hooks, and permission handling. (DONE)
5. [x] **Step 5: Restaurant Owner Portal**: Layout and all 8 owner pages with full CRUD and live order dispatch. (DONE)
6. [x] **Step 6: Customer Swiggy Polish & Features**: Customization sheet, scheduling, wallet page, collections, voice search, animations. (DONE)
7. [x] **Step 7: Verification & Docs**: Full cross-role flow testing, responsive checks at 390px, dark mode validation, README updates. (DONE)
