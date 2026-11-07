import React, { useState, useEffect } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import OwnerLayout from '../../components/layout/OwnerLayout';
import OwnerPending from './OwnerPending';
import OwnerOverview from './OwnerOverview';
import OwnerMenu from './OwnerMenu';
import OwnerOrders from './OwnerOrders';
import OwnerOffers from './OwnerOffers';
import OwnerReviews from './OwnerReviews';
import OwnerAnalytics from './OwnerAnalytics';
import OwnerSettings from './OwnerSettings';
import OwnerSettlements from './OwnerSettlements';
import api from '../../api';

export default function OwnerPortal() {
  const [restaurant, setRestaurant] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchStatus = async () => {
    try {
      const res = await api.get('owner/restaurant/status/');
      setRestaurant(res.data);
    } catch {
      setRestaurant({ is_approved: false });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
  }, []);

  if (loading) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        Loading Partner Portal...
      </div>
    );
  }

  // If not approved, show pending approval screen
  if (!restaurant?.is_approved) {
    return <OwnerPending />;
  }

  return (
    <OwnerLayout
      restaurantName={restaurant.name}
      isAcceptingOrders={restaurant.is_accepting_orders}
      onToggleOpen={(val) => setRestaurant((prev) => ({ ...prev, is_accepting_orders: val }))}
    >
      <Routes>
        <Route path="/" element={<OwnerOverview />} />
        <Route path="/menu" element={<OwnerMenu />} />
        <Route path="/orders" element={<OwnerOrders />} />
        <Route path="/offers" element={<OwnerOffers />} />
        <Route path="/reviews" element={<OwnerReviews />} />
        <Route path="/analytics" element={<OwnerAnalytics />} />
        <Route path="/settlements" element={<OwnerSettlements />} />
        <Route path="/settings" element={<OwnerSettings onUpdateProfile={(p) => setRestaurant((prev) => ({ ...prev, name: p.name }))} />} />
        <Route path="*" element={<Navigate to="/owner" replace />} />
      </Routes>
    </OwnerLayout>
  );
}
