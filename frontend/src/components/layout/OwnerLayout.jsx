import React, { useState, useEffect } from 'react';
import { NavLink, useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, UtensilsCrossed, ShoppingBag, Tag,
  Star, BarChart2, Settings, DollarSign, LogOut,
  Menu, X, Power, Store, Headphones, CheckCircle2, AlertCircle
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { APP_NAME } from '../../config';
import api from '../../api';
import toast from 'react-hot-toast';

const navSections = [
  {
    title: 'OPERATIONS',
    items: [
      { to: '/owner', label: 'Overview', icon: LayoutDashboard, end: true },
      { to: '/owner/orders', label: 'Live Orders', icon: ShoppingBag, badgeKey: 'orders' },
      { to: '/owner/menu', label: 'Menu Catalog', icon: UtensilsCrossed },
    ],
  },
  {
    title: 'GROWTH & FINANCE',
    items: [
      { to: '/owner/offers', label: 'Coupons & Offers', icon: Tag },
      { to: '/owner/reviews', label: 'Customer Reviews', icon: Star },
      { to: '/owner/analytics', label: 'Analytics', icon: BarChart2 },
      { to: '/owner/settlements', label: 'Settlements', icon: DollarSign },
    ],
  },
  {
    title: 'CONFIGURATION',
    items: [
      { to: '/owner/settings', label: 'Store Settings', icon: Settings },
    ],
  },
];

export default function OwnerLayout({ children, restaurantName, isAcceptingOrders, onToggleOpen }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [toggling, setToggling] = useState(false);
  const [activeOrdersCount, setActiveOrdersCount] = useState(0);
  const [accepting, setAccepting] = useState(isAcceptingOrders ?? true);

  useEffect(() => {
    if (isAcceptingOrders !== undefined) {
      setAccepting(isAcceptingOrders);
    }
  }, [isAcceptingOrders]);

  const fetchBadgeCounts = async () => {
    try {
      const res = await api.get('owner/orders/');
      const active = res.data.filter((o) =>
        ['PLACED', 'ACCEPTED', 'PREPARING', 'READY'].includes(o.status)
      ).length;
      setActiveOrdersCount(active);
    } catch {}
  };

  useEffect(() => {
    fetchBadgeCounts();
    const interval = setInterval(fetchBadgeCounts, 10000);
    return () => clearInterval(interval);
  }, []);

  const handleToggle = async () => {
    setToggling(true);
    try {
      const res = await api.post('owner/restaurant/toggle-open/');
      setAccepting(res.data.is_accepting_orders);
      if (onToggleOpen) onToggleOpen(res.data.is_accepting_orders);
      toast.success(
        res.data.is_accepting_orders
          ? 'Store is now OPEN and accepting orders!'
          : 'Store is now CLOSED. New orders paused.'
      );
    } catch {
      toast.error('Failed to change store status');
    } finally {
      setToggling(false);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--bg)' }}>
      {/* Desktop Sidebar */}
      <aside
        style={{
          width: 260,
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
              width: 38,
              height: 38,
              borderRadius: 'var(--radius-md)',
              backgroundColor: 'var(--primary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              flexShrink: 0,
            }}
          >
            <Store size={22} />
          </div>
          <div style={{ overflow: 'hidden' }}>
            <div style={{ fontWeight: 800, fontSize: '1.05rem', letterSpacing: '-0.5px', lineHeight: 1.2 }}>
              {APP_NAME} <span style={{ color: 'var(--primary)', fontSize: '0.72rem', fontWeight: 800 }}>PARTNER</span>
            </div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: 160 }}>
              {restaurantName || 'Restaurant Hub'}
            </div>
          </div>
        </div>

        {/* Scrollable Nav Area */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            display: 'flex',
            flexDirection: 'column',
            padding: '1rem 0.85rem',
            gap: '1.25rem',
          }}
        >
          {/* Grouped Nav Items */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
            {navSections.map((sec) => (
              <div key={sec.title}>
                <div
                  style={{
                    fontSize: '0.72rem',
                    fontWeight: 800,
                    textTransform: 'uppercase',
                    letterSpacing: '0.06em',
                    color: 'var(--muted)',
                    padding: '0.35rem 0.75rem 0.35rem',
                  }}
                >
                  {sec.title}
                </div>
                <nav style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                  {sec.items.map((item) => {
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
                          color: isActive ? 'var(--primary)' : 'var(--ink)',
                          backgroundColor: isActive ? 'rgba(255, 107, 53, 0.08)' : 'transparent',
                          transition: 'all 0.15s ease',
                        })}
                      >
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem' }}>
                          <Icon size={18} />
                          <span>{item.label}</span>
                        </div>
                        {item.badgeKey === 'orders' && activeOrdersCount > 0 && (
                          <span
                            style={{
                              backgroundColor: 'var(--primary)',
                              color: '#fff',
                              fontSize: '0.72rem',
                              fontWeight: 700,
                              padding: '0.1rem 0.45rem',
                              borderRadius: 999,
                            }}
                          >
                            {activeOrdersCount}
                          </span>
                        )}
                      </NavLink>
                    );
                  })}
                </nav>
              </div>
            ))}
          </div>

          {/* Spacer to push widgets down */}
          <div style={{ flex: 1, minHeight: '1.5rem' }} />

          {/* Lower Section: Store Status & Partner Support */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {/* Store Quick Status Widget */}
            <div
              style={{
                padding: '0.85rem',
                backgroundColor: accepting ? 'rgba(27, 166, 114, 0.06)' : 'rgba(229, 72, 77, 0.06)',
                border: `1px solid ${accepting ? 'rgba(27, 166, 114, 0.2)' : 'rgba(229, 72, 77, 0.2)'}`,
                borderRadius: 'var(--radius-md)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                <span
                  style={{
                    fontSize: '0.72rem',
                    fontWeight: 800,
                    textTransform: 'uppercase',
                    color: accepting ? 'var(--success)' : 'var(--danger)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.35rem',
                  }}
                >
                  <span
                    style={{
                      width: 7,
                      height: 7,
                      borderRadius: '50%',
                      backgroundColor: accepting ? 'var(--success)' : 'var(--danger)',
                      boxShadow: accepting ? '0 0 6px var(--success)' : 'none',
                    }}
                  />
                  {accepting ? 'Store Accepting' : 'Orders Paused'}
                </span>
                <span style={{ fontSize: '0.68rem', color: 'var(--muted)' }}>5s sync</span>
              </div>
              <p style={{ margin: 0, fontSize: '0.73rem', color: 'var(--muted)', lineHeight: 1.35 }}>
                {accepting
                  ? 'Kitchen is online. Accepting customer orders.'
                  : 'Orders paused. Diners cannot order currently.'}
              </p>
              <button
                onClick={handleToggle}
                disabled={toggling}
                style={{
                  marginTop: '0.55rem',
                  width: '100%',
                  padding: '0.42rem 0.6rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: accepting ? 'rgba(229, 72, 77, 0.12)' : 'var(--success)',
                  color: accepting ? 'var(--danger)' : '#fff',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '0.35rem',
                  transition: 'opacity 0.15s ease',
                }}
              >
                <Power size={13} />
                <span>{accepting ? 'Pause Store' : 'Go Live Now'}</span>
              </button>
            </div>

            {/* Partner Help Card */}
            <div
              style={{
                padding: '0.75rem',
                backgroundColor: 'var(--bg)',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.78rem', fontWeight: 700, color: 'var(--ink)' }}>
                  <Headphones size={14} color="var(--primary)" />
                  <span>Partner Helpdesk</span>
                </div>
                <span style={{ fontSize: '0.65rem', color: 'var(--success)', fontWeight: 700 }}>24/7 LIVE</span>
              </div>
              <p style={{ margin: '0.3rem 0 0', fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.35 }}>
                Priority helpline: <strong>1800-FOODZO</strong> or chat with partner support.
              </p>
            </div>
          </div>
        </div>

        {/* User Profile & Sign Out Footer */}
        <div style={{ padding: '0.85rem 1rem', borderTop: '1px solid var(--border)', backgroundColor: 'var(--surface)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', overflow: 'hidden' }}>
              <div
                style={{
                  width: 32,
                  height: 32,
                  borderRadius: '50%',
                  backgroundColor: 'var(--primary)',
                  color: '#fff',
                  fontWeight: 700,
                  fontSize: '0.85rem',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                {user?.username?.charAt(0).toUpperCase() || 'P'}
              </div>
              <div style={{ overflow: 'hidden' }}>
                <div style={{ fontSize: '0.82rem', fontWeight: 700, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {user?.username || 'Partner'}
                </div>
                <div style={{ fontSize: '0.7rem', color: 'var(--muted)' }}>Merchant Partner</div>
              </div>
            </div>

            <button
              onClick={handleLogout}
              title="Sign Out"
              style={{
                background: 'none',
                border: 'none',
                padding: '0.4rem',
                borderRadius: 'var(--radius-sm)',
                color: 'var(--danger)',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        {/* Top Navbar */}
        <header
          style={{
            height: 64,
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
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              style={{
                display: 'none',
                background: 'none',
                border: 'none',
                color: 'var(--ink)',
                cursor: 'pointer',
              }}
              className="show-mobile"
            >
              {mobileMenuOpen ? <X size={24} /> : <Menu size={24} />}
            </button>
            <h2 style={{ fontSize: '1.1rem', fontWeight: 700, margin: 0 }}>
              {restaurantName || 'Restaurant Portal'}
            </h2>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            {/* Open / Closed Toggle Switch */}
            <button
              onClick={handleToggle}
              disabled={toggling}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                padding: '0.45rem 0.9rem',
                borderRadius: 999,
                border: `1.5px solid ${accepting ? 'var(--success)' : 'var(--danger)'}`,
                backgroundColor: accepting ? 'rgba(27, 166, 114, 0.1)' : 'rgba(229, 72, 77, 0.1)',
                color: accepting ? 'var(--success)' : 'var(--danger)',
                fontWeight: 700,
                fontSize: '0.82rem',
                cursor: 'pointer',
                transition: 'all 0.2s',
              }}
              title="Toggle Online Store Order Reception"
            >
              <Power size={14} />
              <span>{accepting ? 'ACCEPTING ORDERS' : 'STORE PAUSED'}</span>
            </button>

            <button
              onClick={toggleTheme}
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
              aria-label="Toggle Theme"
            >
              {theme === 'dark' ? '☀️' : '🌙'}
            </button>
          </div>
        </header>

        {/* Mobile Navigation Drawer */}
        {mobileMenuOpen && (
          <div
            style={{
              position: 'fixed',
              top: 64,
              left: 0,
              right: 0,
              bottom: 0,
              backgroundColor: 'var(--surface)',
              zIndex: 99,
              padding: '1.25rem 1rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '1rem',
              overflowY: 'auto',
            }}
          >
            {navSections.map((sec) => (
              <div key={sec.title} style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                <div style={{ fontSize: '0.72rem', fontWeight: 800, textTransform: 'uppercase', color: 'var(--muted)', paddingLeft: '0.5rem' }}>
                  {sec.title}
                </div>
                {sec.items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    onClick={() => setMobileMenuOpen(false)}
                    style={({ isActive }) => ({
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.75rem 1rem',
                      borderRadius: 'var(--radius-md)',
                      textDecoration: 'none',
                      fontSize: '0.95rem',
                      fontWeight: isActive ? 700 : 500,
                      color: isActive ? 'var(--primary)' : 'var(--ink)',
                      backgroundColor: isActive ? 'rgba(255, 107, 53, 0.08)' : 'transparent',
                    })}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                      <item.icon size={20} />
                      <span>{item.label}</span>
                    </div>
                    {item.badgeKey === 'orders' && activeOrdersCount > 0 && (
                      <span
                        style={{
                          backgroundColor: 'var(--primary)',
                          color: '#fff',
                          fontSize: '0.72rem',
                          fontWeight: 700,
                          padding: '0.1rem 0.45rem',
                          borderRadius: 999,
                        }}
                      >
                        {activeOrdersCount}
                      </span>
                    )}
                  </NavLink>
                ))}
              </div>
            ))}

            <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid var(--border)' }}>
              <button
                onClick={handleLogout}
                style={{
                  width: '100%',
                  padding: '0.75rem 1rem',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--danger)',
                  backgroundColor: 'rgba(229, 72, 77, 0.08)',
                  color: 'var(--danger)',
                  fontWeight: 700,
                  fontSize: '0.9rem',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '0.5rem',
                  cursor: 'pointer',
                }}
              >
                <LogOut size={18} />
                <span>Sign Out ({user?.username || 'Partner'})</span>
              </button>
            </div>
          </div>
        )}

        {/* Main Content Body */}
        <main style={{ flex: 1, padding: '1.5rem', maxWidth: 1280, width: '100%', margin: '0 auto' }}>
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
