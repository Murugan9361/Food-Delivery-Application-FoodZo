import React, { Suspense, lazy, useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { CartProvider } from './context/CartContext';
import { ThemeProvider } from './context/ThemeContext';
import Header from './components/layout/Header';
import BottomNav from './components/layout/BottomNav';
import Footer from './components/layout/Footer';
import PageContainer from './components/layout/PageContainer';
import Toast from './components/ui/Toast';
import ProtectedRoute from './components/ProtectedRoute';
import Modal from './components/ui/Modal';
import AddressPicker from './components/AddressPicker';
import LocationGate from './components/LocationGate';
import { useUserLocation } from './hooks/useUserLocation';
import Skeleton from './components/ui/Skeleton';
import api from './api';

const Home = lazy(() => import('./pages/Home'));
const Search = lazy(() => import('./pages/Search'));
const RestaurantPage = lazy(() => import('./pages/RestaurantPage'));
const Cart = lazy(() => import('./pages/Cart'));
const Login = lazy(() => import('./pages/Login'));
const Register = lazy(() => import('./pages/Register'));
const Checkout = lazy(() => import('./pages/Checkout'));
const OrderSuccess = lazy(() => import('./pages/OrderSuccess'));
const MyOrders = lazy(() => import('./pages/MyOrders'));
const TrackOrder = lazy(() => import('./pages/TrackOrder'));
const Favorites = lazy(() => import('./pages/Favorites'));
const Profile = lazy(() => import('./pages/Profile'));
const Addresses = lazy(() => import('./pages/Addresses'));
const Offers = lazy(() => import('./pages/Offers'));
const DeliveryDashboard = lazy(() => import('./pages/DeliveryDashboard'));
const Wallet = lazy(() => import('./pages/Wallet'));
const OwnerPortal = lazy(() => import('./pages/owner/OwnerPortal'));
const SuperAdminPortal = lazy(() => import('./pages/superadmin/SuperAdminPortal'));
const MapsCheck = lazy(() => import('./pages/MapsCheck'));

function PageLoader() {
  return (
    <div style={{ maxWidth: 960, margin: '2rem auto', padding: '1rem' }}>
      <Skeleton height={200} borderRadius="var(--radius-lg)" style={{ marginBottom: '1.5rem' }} />
      <Skeleton height={30} width="60%" style={{ marginBottom: '1rem' }} />
      <Skeleton height={20} width="40%" style={{ marginBottom: '1.5rem' }} />
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1rem' }}>
        {[1, 2, 3].map((i) => (
          <Skeleton key={i} height={180} borderRadius="var(--radius-md)" />
        ))}
      </div>
    </div>
  );
}

function MainLayout() {
  const { user } = useAuth();
  const location = useLocation();
  const [userLocationText, setUserLocationText] = useState('T. Nagar, Chennai');
  const [addressModalOpen, setAddressModalOpen] = useState(false);
  const [locationGateOpen, setLocationGateOpen] = useState(false);
  const { requestLocation, setManualLocation, permissionState, loading: gpsLoading, error: gpsError } = useUserLocation();

  useEffect(() => {
    // Only check saved addresses if user is authenticated and on customer route
    if (location.pathname.startsWith('/owner') || location.pathname.startsWith('/superadmin') || location.pathname.startsWith('/delivery')) return;
    const token = localStorage.getItem('access');
    if (!user || !token || user.role !== 'CUSTOMER') {
      setUserLocationText('T. Nagar, Chennai');
      return;
    }

    api.get('addresses/').then((res) => {
      if (Array.isArray(res.data) && res.data.length > 0) {
        const def = res.data.find((a) => a.is_default) || res.data[0];
        if (def) {
          setUserLocationText(`${def.label} - ${def.address_line.slice(0, 25)}...`);
        }
      }
    }).catch(() => {});
  }, [user, location.pathname]);

  const handleGpsDetect = async () => {
    const coords = await requestLocation();
    if (coords) {
      setUserLocationText(`GPS (${coords.lat.toFixed(3)}, ${coords.lng.toFixed(3)})`);
      setLocationGateOpen(false);
      setAddressModalOpen(false);
    }
  };

  // Full-screen dedicated layout for Super Admin Portal
  if (location.pathname.startsWith('/superadmin')) {
    return (
      <div style={{ minHeight: '100vh', width: '100%' }}>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route
              path="/superadmin/*"
              element={
                <ProtectedRoute role="SUPER_ADMIN">
                  <SuperAdminPortal />
                </ProtectedRoute>
              }
            />
          </Routes>
        </Suspense>
        <Toast />
      </div>
    );
  }

  // Full-screen dedicated layout for Restaurant Owner Portal (removes customer header/container margins)
  if (location.pathname.startsWith('/owner')) {
    return (
      <div style={{ minHeight: '100vh', width: '100%' }}>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route
              path="/owner/*"
              element={
                <ProtectedRoute role="RESTAURANT_OWNER">
                  <OwnerPortal />
                </ProtectedRoute>
              }
            />
          </Routes>
        </Suspense>
        <Toast />
      </div>
    );
  }

  // Full-screen dedicated layout for Delivery Partner / Rider Portal (removes customer header/container margins)
  if (location.pathname.startsWith('/delivery') || location.pathname.startsWith('/rider')) {
    return (
      <div style={{ minHeight: '100vh', width: '100%' }}>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route
              path="/delivery/*"
              element={
                <ProtectedRoute role="DELIVERY">
                  <DeliveryDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/delivery"
              element={
                <ProtectedRoute role="DELIVERY">
                  <DeliveryDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/rider/*"
              element={
                <ProtectedRoute role="DELIVERY">
                  <DeliveryDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/rider"
              element={
                <ProtectedRoute role="DELIVERY">
                  <DeliveryDashboard />
                </ProtectedRoute>
              }
            />
          </Routes>
        </Suspense>
        <Toast />
      </div>
    );
  }

  // Automatic portal redirection for role-specific portals (prevents non-customers from rendering customer layout)
  if (user && !location.pathname.startsWith('/login') && !location.pathname.startsWith('/register')) {
    if (user.role === 'SUPER_ADMIN' && !location.pathname.startsWith('/superadmin')) {
      return <Navigate to="/superadmin" replace />;
    }
    if (user.role === 'RESTAURANT_OWNER' && !location.pathname.startsWith('/owner')) {
      return <Navigate to="/owner" replace />;
    }
    if ((user.role === 'RIDER' || user.role === 'DELIVERY') && !location.pathname.startsWith('/delivery') && !location.pathname.startsWith('/rider')) {
      return <Navigate to="/delivery" replace />;
    }
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <Header
        userAddress={userLocationText}
        onOpenAddressModal={() => setAddressModalOpen(true)}
      />

      <PageContainer style={{ flex: 1 }}>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/search" element={<Search />} />
            <Route path="/restaurant/:id" element={<RestaurantPage />} />
            <Route path="/cart" element={<Cart />} />
            <Route path="/offers" element={<Offers />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />

            {/* Customer Protected Routes */}
            <Route path="/checkout" element={
              <ProtectedRoute role="CUSTOMER"><Checkout /></ProtectedRoute>
            } />
            <Route path="/order-success/:id" element={
              <ProtectedRoute role="CUSTOMER"><OrderSuccess /></ProtectedRoute>
            } />
            <Route path="/orders" element={
              <ProtectedRoute role="CUSTOMER"><MyOrders /></ProtectedRoute>
            } />
            <Route path="/track/:id" element={
              <ProtectedRoute role="CUSTOMER"><TrackOrder /></ProtectedRoute>
            } />
            <Route path="/favorites" element={
              <ProtectedRoute role="CUSTOMER"><Favorites /></ProtectedRoute>
            } />
            <Route path="/profile" element={
              <ProtectedRoute><Profile /></ProtectedRoute>
            } />
            <Route path="/addresses" element={
              <ProtectedRoute role="CUSTOMER"><Addresses /></ProtectedRoute>
            } />
            <Route path="/wallet" element={
              <ProtectedRoute role="CUSTOMER"><Wallet /></ProtectedRoute>
            } />

            {/* Redirections for Portal Routes if hit inside main layout */}
            <Route path="/delivery/*" element={<Navigate to="/delivery" replace />} />
            <Route path="/delivery" element={<Navigate to="/delivery" replace />} />
            <Route path="/owner/*" element={<Navigate to="/owner" replace />} />
            <Route path="/superadmin/*" element={<Navigate to="/superadmin" replace />} />

            {/* Development Diagnostics */}
            {import.meta.env.DEV && (
              <Route path="/dev/maps-check" element={<MapsCheck />} />
            )}

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </PageContainer>

      <Footer />
      <BottomNav />
      <Toast />

      {/* Quick Location Picker Modal */}
      <Modal
        isOpen={addressModalOpen}
        onClose={() => setAddressModalOpen(false)}
        title="Set Delivery Location"
      >
        <div style={{ padding: '0.5rem 0' }}>
          <div style={{ marginBottom: '1rem' }}>
            <button
              type="button"
              onClick={() => setLocationGateOpen(true)}
              style={{
                width: '100%',
                padding: '0.75rem',
                borderRadius: 'var(--radius-md)',
                border: '1.5px solid var(--primary)',
                backgroundColor: 'rgba(255,107,53,0.06)',
                color: 'var(--primary)',
                fontWeight: 700,
                fontSize: '0.9rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 8,
              }}
            >
              🎯 Detect GPS Location Automatically
            </button>
          </div>

          <p style={{ color: 'var(--muted)', fontSize: '0.88rem', marginBottom: '1rem' }}>
            Or select your location pin on the map:
          </p>
          <AddressPicker
            onSelect={(loc) => {
              setUserLocationText(loc.address.slice(0, 30) + '...');
              setManualLocation({ lat: loc.lat, lng: loc.lng }, loc.address);
              setAddressModalOpen(false);
            }}
          />
        </div>
      </Modal>

      {/* Geolocation Pre-Permission Gate */}
      <LocationGate
        isOpen={locationGateOpen}
        onClose={() => setLocationGateOpen(false)}
        onAllowLocation={handleGpsDetect}
        onSelectManual={() => {
          setLocationGateOpen(false);
          setAddressModalOpen(true);
        }}
        permissionState={permissionState}
        loading={gpsLoading}
        error={gpsError}
      />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <CartProvider>
            <MainLayout />
          </CartProvider>
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  );
}
