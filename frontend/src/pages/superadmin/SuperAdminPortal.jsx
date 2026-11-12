import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import SuperAdminLayout from '../../components/layout/SuperAdminLayout';
import Dashboard from './Dashboard';
import Users from './Users';
import LiveMap from './LiveMap';
import Restaurants from './Restaurants';
import Riders from './Riders';
import Orders from './Orders';
import Customers from './Customers';
import Alerts from './Alerts';
import AuditLog from './AuditLog';
import NotificationLogs from './NotificationLogs';
import Settings from './Settings';

export default function SuperAdminPortal() {
  return (
    <SuperAdminLayout>
      <Routes>
        <Route index element={<Dashboard />} />
        <Route path="users" element={<Users />} />
        <Route path="map" element={<LiveMap />} />
        <Route path="restaurants" element={<Restaurants />} />
        <Route path="riders" element={<Riders />} />
        <Route path="orders" element={<Orders />} />
        <Route path="customers" element={<Customers />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="audit" element={<AuditLog />} />
        <Route path="notifications" element={<NotificationLogs />} />
        <Route path="settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/superadmin" replace />} />
      </Routes>
    </SuperAdminLayout>
  );
}
