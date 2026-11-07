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
| **Delivery Partner** | `rider` | `rider1234` | http://localhost:5173/delivery | Live GPS trip mode, earnings hub |
| **Admin (Superuser)** | `admin` | `admin1234` | http://127.0.0.1:8000/admin | Restaurant approval action & model administration |

---

## 🗺️ Google Maps API Key Setup (Optional)

1. Create an API key in [Google Cloud Console](https://console.cloud.google.com) with Maps JavaScript, Places, Directions, and Geocoding APIs enabled.
2. Create or edit `frontend/.env`:
```
VITE_GOOGLE_MAPS_API_KEY=your_google_maps_key
```
3. Restart the frontend server (`npm run dev`).
*(Note: If no key is set, the application automatically uses an interactive coordinate-grid fallback view without errors).*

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
