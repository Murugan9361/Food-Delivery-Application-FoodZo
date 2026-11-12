import React, { useState, useEffect } from 'react';
import { NavLink, useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, MapPin, Store, Bike, ShoppingBag, Users,
  AlertTriangle, ShieldCheck, Settings, LogOut, Menu, X, Sun, Moon,
  Bell, CheckCircle2, RefreshCw
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { APP_NAME } from '../../config';
import api from '../../api';

const navItems = [
  { to: '/superadmin', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/superadmin/users', label: 'Users', icon: Users },
  { to: '/superadmin/map', label: 'Live Map', icon: MapPin },
  { to: '/superadmin/restaurants', label: 'Restaurants', icon: Store },
  { to: '/superadmin/riders', label: 'Riders', icon: Bike },
  { to: '/superadmin/orders', label: 'Orders', icon: ShoppingBag },
  { to: '/superadmin/customers', label: 'Customers', icon: Users },
  { to: '/superadmin/alerts', label: 'Alerts', icon: AlertTriangle, badgeKey: 'alerts' },
  { to: '/superadmin/audit', label: 'Audit Log', icon: ShieldCheck },
  { to: '/superadmin/notifications', label: 'Notifications', icon: Bell },
  { to: '/superadmin/settings', label: 'Settings', icon: Settings },
];

export default function SuperAdminLayout({ children }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openAlertsCount, setOpenAlertsCount] = useState(0);

  const fetchAlertCount = async () => {
    try {
      const res = await api.get('superadmin/alerts/?status=OPEN');
      const count = Array.isArray(res.data) ? res.data.length : (res.data?.results?.length ?? 0);
      setOpenAlertsCount(count);
    } catch {}
  };

  useEffect(() => {
    fetchAlertCount();
    const interval = setInterval(fetchAlertCount, 15000);
    return () => clearInterval(interval);
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--bg)' }}>
      {/* Desktop Sidebar */}
      <aside
        style={{
          width: 250,
          backgroundColor: 'var(--surface)',
          borderRight: '1px solid var(--border)',
          display: 'flex',
          flexDirection: 'column',
          position: 'sticky',
          top: 0,
          height: '100vh',
          zIndex: 100,
          flexShrink: 0,
        }}
        className="hide-mobile"
      >
        {/* Brand Header */}
        <div style={{ padding: '1.25rem 1.25rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 'var(--radius-md)',
              backgroundColor: '#1E293B',
              border: '1.5px solid #E11D48',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              flexShrink: 0,
            }}
          >
            <ShieldCheck size={20} color="#E11D48" />
          </div>
          <div>
            <div style={{ fontWeight: 800, fontSize: '1rem', letterSpacing: '-0.3px', display: 'flex', alignItems: 'center', gap: 6 }}>
              {APP_NAME} <span style={{ backgroundColor: '#E11D48', color: '#fff', fontSize: '0.62rem', fontWeight: 800, padding: '1px 6px', borderRadius: 4 }}>SUPER ADMIN</span>
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Central Command</div>
          </div>
        </div>

        {/* Navigation Links */}
        <nav style={{ flex: 1, padding: '1rem 0.75rem', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                style={({ isActive }) => ({
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '0.65rem 0.85rem',
                  borderRadius: 'var(--radius-md)',
                  textDecoration: 'none',
                  fontSize: '0.88rem',
                  fontWeight: isActive ? 700 : 500,
                  color: isActive ? '#E11D48' : 'var(--ink)',
                  backgroundColor: isActive ? 'rgba(225, 29, 72, 0.08)' : 'transparent',
                  transition: 'all 0.15s ease',
                })}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  <Icon size={18} />
                  <span>{item.label}</span>
                </div>
                {item.badgeKey === 'alerts' && openAlertsCount > 0 && (
                  <span
                    style={{
                      backgroundColor: '#E11D48',
                      color: '#fff',
                      fontSize: '0.7rem',
                      fontWeight: 700,
                      padding: '0.1rem 0.45rem',
                      borderRadius: 999,
                    }}
                  >
                    {openAlertsCount}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* User Footer */}
        <div style={{ padding: '0.85rem 1rem', borderTop: '1px solid var(--border)', backgroundColor: 'var(--surface)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div style={{ overflow: 'hidden' }}>
              <div style={{ fontSize: '0.82rem', fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {user?.username || 'Super Admin'}
              </div>
              <div style={{ fontSize: '0.7rem', color: '#E11D48', fontWeight: 600 }}>Master Administrator</div>
            </div>
            <button
              onClick={handleLogout}
              title="Sign Out"
              data-testid="sa-nav-logout"
              aria-label="Sign Out Super Admin"
              style={{
                background: 'none',
                border: 'none',
                padding: '0.4rem',
                borderRadius: 'var(--radius-sm)',
                color: 'var(--danger)',
                cursor: 'pointer',
              }}
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        {/* Top Navbar */}
        <header
          style={{
            height: 60,
            backgroundColor: 'var(--surface)',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '0 1.5rem',
            position: 'sticky',
            top: 0,
            zIndex: 90,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <button
              onClick={() => setMobileOpen(!mobileOpen)}
              style={{
                display: 'none',
                background: 'none',
                border: 'none',
                color: 'var(--ink)',
                cursor: 'pointer',
              }}
              className="show-mobile"
            >
              {mobileOpen ? <X size={22} /> : <Menu size={22} />}
            </button>
            <span style={{ fontSize: '0.95rem', fontWeight: 700, color: 'var(--ink)' }}>
              Super Admin Control Center
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            {/* Live indicator */}
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                fontSize: '0.75rem',
                fontWeight: 600,
                color: '#10B981',
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                padding: '0.3rem 0.65rem',
                borderRadius: 999,
              }}
            >
              <span style={{ width: 7, height: 7, borderRadius: '50%', backgroundColor: '#10B981', display: 'inline-block' }} />
              Live Sync Active
            </div>

            {/* Alert Bell */}
            <button
              onClick={() => navigate('/superadmin/alerts')}
              style={{
                position: 'relative',
                background: 'none',
                border: '1px solid var(--border)',
                borderRadius: '50%',
                width: 36,
                height: 36,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--ink)',
              }}
              title="View Anomaly Alerts"
            >
              <Bell size={16} />
              {openAlertsCount > 0 && (
                <span
                  style={{
                    position: 'absolute',
                    top: -3,
                    right: -3,
                    backgroundColor: '#E11D48',
                    color: '#fff',
                    fontSize: '0.65rem',
                    fontWeight: 700,
                    width: 17,
                    height: 17,
                    borderRadius: '50%',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  {openAlertsCount}
                </span>
              )}
            </button>

            {/* Theme Toggle */}
            <button
              onClick={toggleTheme}
              data-testid="sa-nav-theme-toggle"
              aria-label="Toggle Theme"
              style={{
                background: 'none',
                border: '1px solid var(--border)',
                borderRadius: '50%',
                width: 36,
                height: 36,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--ink)',
              }}
              title="Toggle Theme"
            >
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            </button>
          </div>
        </header>

        {/* Mobile Navigation Drawer */}
        {mobileOpen && (
          <div
            style={{
              position: 'fixed',
              top: 60,
              left: 0,
              right: 0,
              bottom: 0,
              backgroundColor: 'var(--surface)',
              zIndex: 99,
              padding: '1rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.5rem',
              overflowY: 'auto',
            }}
          >
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                style={({ isActive }) => ({
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.75rem',
                  padding: '0.85rem 1rem',
                  borderRadius: 'var(--radius-md)',
                  textDecoration: 'none',
                  fontSize: '0.95rem',
                  fontWeight: isActive ? 700 : 500,
                  color: isActive ? '#E11D48' : 'var(--ink)',
                  backgroundColor: isActive ? 'rgba(225, 29, 72, 0.08)' : 'transparent',
                })}
              >
                <item.icon size={20} />
                <span>{item.label}</span>
              </NavLink>
            ))}
          </div>
        )}

        {/* Main View Container */}
        <main style={{ flex: 1, padding: '1.5rem', maxWidth: 1400, width: '100%', margin: '0 auto' }}>
          {children}
        </main>
      </div>

      <style>{`
        @media (max-width: 768px) {
          .hide-mobile { display: none !important; }
          .show-mobile { display: block !important; }
        }
      `}</style>
    </div>
  );
}
