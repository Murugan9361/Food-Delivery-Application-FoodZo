import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, role }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  
  if (role) {
    const isRiderMatch = (role === 'RIDER' || role === 'DELIVERY') && (user.role === 'RIDER' || user.role === 'DELIVERY');
    const isExactMatch = user.role === role;
    if (!isExactMatch && !isRiderMatch) {
      if (user.role === 'SUPER_ADMIN') return <Navigate to="/superadmin" replace />;
      if (user.role === 'RESTAURANT_OWNER') return <Navigate to="/owner" replace />;
      if (user.role === 'DELIVERY' || user.role === 'RIDER') return <Navigate to="/delivery" replace />;
      return <Navigate to="/" replace />;
    }
  }
  return children;
}

