import React, { Suspense, lazy, useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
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
  const [userLocationText, setUserLocationText] = useState('T. Nagar, Chennai');
  const [addressModalOpen, setAddressModalOpen] = useState(false);

  useEffect(() => {
    // Check saved address
    api.get('addresses/').then((res) => {
      const def = res.data.find((a) => a.is_default) || res.data[0];
      if (def) {
        setUserLocationText(`${def.label} - ${def.address_line.slice(0, 25)}...`);
      }
    }).catch(() => {});
  }, []);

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

            {/* Delivery Partner Protected Route */}
            <Route path="/delivery" element={
              <ProtectedRoute role="DELIVERY"><DeliveryDashboard /></ProtectedRoute>
            } />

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
          <p style={{ color: 'var(--muted)', fontSize: '0.88rem', marginBottom: '1rem' }}>
            Select your location on the map to see restaurants and delivery estimates near you.
          </p>
          <AddressPicker
            onSelect={(loc) => {
              setUserLocationText(loc.address.slice(0, 30) + '...');
              setAddressModalOpen(false);
            }}
          />
        </div>
      </Modal>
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
