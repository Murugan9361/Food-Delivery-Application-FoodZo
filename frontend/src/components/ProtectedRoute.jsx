import React from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, role }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) {
    if (user.role === 'SUPER_ADMIN') return <Navigate to="/superadmin" replace />;
    if (user.role === 'RESTAURANT_OWNER') return <Navigate to="/owner" replace />;
    if (user.role === 'DELIVERY') return <Navigate to="/delivery" replace />;
    return <Navigate to="/" replace />;
  }
  return children;
}

