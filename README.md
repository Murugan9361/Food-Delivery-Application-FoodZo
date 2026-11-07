# 🍛 FoodZo – Premium Swiggy-Style Food Delivery Platform

FoodZo is a full-stack, modular, high-performance food delivery web application built with **Django REST Framework** + **React 18 (Vite)**, inspired by modern food delivery platforms like Swiggy and Zomato.

---

## 🌟 Key Features

### 1. Brand & Design System
- **Brand**: **FoodZo** (configured centrally in `src/config.js`)
- **Typography**: `Poppins` for headings, `Inter` for body
- **Design Tokens**: Configured in `src/styles/tokens.css` with primary orange (`#FF6B35`), dark mode tokens under `[data-theme='dark']`, layered elevation shadows, and 14px card radii
- **Theme**: Seamless Light / Dark mode with auto-detection of `prefers-color-scheme` and local storage persistence
- **Motion**: Page transitions and interactive feedback powered by `framer-motion`
- **Component Library**: Modular UI elements (`Button`, `IconButton`, `Card`, `Badge`, `Chip`, `Skeleton`, `Modal`, `Drawer`, `Rating`, `QtyStepper`, `EmptyState`, `Toggle`, `Input`, `Select`, `Tabs`, `Stepper`, `Toast`)

### 2. Customer Experience
- **Home**: Banner carousel with auto-play & pause on hover, "What's on your mind?" cuisine chips, quick filters (Pure Veg, 4.0+ Rating, Fast Delivery, Offers, Sort), top restaurant cards with offer ribbons and favorite toggles, and "Order Again" cards
- **Search**: Debounced real-time suggestions (300ms) with local search history and tabs for Restaurants vs. Dishes
- **Restaurant Details**: Hero banner, category tabs with smooth scroll-spy, Veg-only toggle, dish cards with image fallback, bestseller badges, and bottom floating cart bar
- **Cart & Offers**: Free delivery progress prompt (orders >= ₹499), delivery instructions, live coupon validation with "View Offers" drawer (e.g. `WELCOME50`, `FLAT75`, `FREEDEL`), 100% rider tip selector, and full itemized bill breakdown
- **Checkout & Addresses**: Saved address cards (Home, Work, Other) with interactive Google Maps & Geocoding address picker, contact phone, and multiple payment methods (COD, Instant UPI test mode, Card test mode)
- **Order Tracking**: Animated vertical timeline of order events (`PLACED` → `PREPARING` → `READY` → `OUT_FOR_DELIVERY` → `DELIVERED`), Google Maps live route with moving rider pin, customer live location streaming, and rider call link
- **Reviews & Ratings**: Post-delivery rating modal with 5-star restaurant rating, rider rating, and comments that dynamically recalculate the restaurant's average rating
- **Reorder**: 1-click reorder that refills the cart with currently available items

### 3. Delivery Partner Experience
- **Dashboard with Tabs**: Deliveries, Earnings, and History
- **Online / Offline Toggle**: Offline partners are hidden from dispatch
- **Delivery Requests**: Restaurant pickup, customer drop address, and earnings payout
- **Active Trip Mode**: Live GPS map, direct Google Maps turn-by-turn navigation, and customer phone call shortcut
- **Proximity Enforcement**: Server-side haversine validation (150m radius) before marking order as `DELIVERED`
- **Earnings Hub**: Daily, weekly, and total earnings, tips breakdown, interactive SVG weekly earnings bar chart, and payout log
- **Celebration Modal**: Rewarding completion animation on successful delivery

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

# Run unit tests
python manage.py test food --verbosity=2

# Start server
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

## 🔑 Test Credentials

| Role | Username | Password | Dashboard URL |
|---|---|---|---|
| **Customer** | `demo` | `demo1234` | http://localhost:5173 |
| **Delivery Partner** | `rider` | `rider1234` | http://localhost:5173/delivery |
| **Admin** | `admin` | `admin1234` | http://127.0.0.1:8000/admin |

---

## 🗺️ Google Maps API Key Setup (Optional)

1. Create a key in [Google Cloud Console](https://console.cloud.google.com) with Maps JavaScript, Places, Directions, and Geocoding APIs enabled.
2. Create `frontend/.env`:
```
VITE_GOOGLE_MAPS_API_KEY=your_google_maps_key
```
3. Restart frontend server (`npm run dev`).
*(Note: If no key is set, the app gracefully falls back to coordinates and manual address input without crashing).*

---

## 📱 Mobile Testing & Phone GPS (ngrok HTTPS)

Browsers restrict Geolocation to `localhost` or HTTPS. For testing real GPS on physical mobile phones:

```powershell
# In terminal 1:
ngrok http 8000

# In terminal 2:
ngrok http 5173
```
Update `ALLOWED_HOSTS = ['*']` in `backend/config/settings.py` and access the HTTPS frontend ngrok URL on your smartphone.
