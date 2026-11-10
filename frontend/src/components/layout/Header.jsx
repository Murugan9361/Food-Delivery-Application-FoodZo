import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  MapPin, Search, ShoppingBag, Sun, Moon, User as UserIcon,
  LogOut, Heart, Tag, ChevronDown, Bell, Wallet, Store, Check, CheckCheck
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useTheme } from '../../context/ThemeContext';
import { APP_NAME } from '../../config';
import IconButton from '../ui/IconButton';
import Drawer from '../ui/Drawer';
import api from '../../api';

export default function Header({ userAddress = 'Chennai, TN', onOpenAddressModal }) {
  const { user, logout } = useAuth();
  const { itemCount } = useCart();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();

  const [profileOpen, setProfileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState([]);

  // Fetch unread notifications
  const fetchNotifications = async () => {
    if (!user) return;
    try {
      const res = await api.get('notifications/');
      setNotifications(res.data.notifications || []);
      setUnreadCount(res.data.unread_count || 0);
    } catch {}
  };

  useEffect(() => {
    fetchNotifications();
    const interval = setInterval(fetchNotifications, 20000);
    return () => clearInterval(interval);
  }, [user]);

  const handleMarkAllRead = async () => {
    try {
      await api.patch('notifications/', {});
      setUnreadCount(0);
      setNotifications(notifications.map(n => ({ ...n, is_read: true })));
    } catch {}
  };

  const isCustomerOrGuest = !user || user.role === 'CUSTOMER';
  const isRider = user?.role === 'RIDER' || user?.role === 'DELIVERY';

  const handleLogout = () => {
    logout();
    setProfileOpen(false);
    navigate('/login');
  };

  return (
    <header
      style={{
        position: 'sticky',
        top: 0,
        zIndex: 50,
        background: 'var(--surface)',
        borderBottom: '1px solid var(--border)',
        boxShadow: 'var(--shadow-sm)',
        transition: 'background-color 0.2s ease',
      }}
    >
      <div
        style={{
          maxWidth: 'var(--max-content-width)',
          margin: '0 auto',
          padding: '0 var(--space-4)',
          height: 'var(--header-height)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 'var(--space-4)',
        }}
      >
        {/* Left: Logo & Location Pill */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-5)' }}>
          <Link to="/" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            {/* SVG Logo */}
            <svg width="34" height="34" viewBox="0 0 100 100" fill="none">
              <rect width="100" height="100" rx="28" fill="url(#paint0_linear)" />
              <path
                d="M30 65C30 52 40 42 50 42C60 42 70 52 70 65H30Z"
                fill="#FFFFFF"
              />
              <path
                d="M50 32C50 32 46 25 50 20C54 25 50 32 50 32Z"
                fill="#FFFFFF"
              />
              <circle cx="50" cy="38" r="4" fill="#FFFFFF" />
              <defs>
                <linearGradient id="paint0_linear" x1="0" y1="0" x2="100" y2="100" gradientUnits="userSpaceOnUse">
                  <stop stopColor="#FF6B35" />
                  <stop offset="1" stopColor="#E5551F" />
                </linearGradient>
              </defs>
            </svg>
            <span
              style={{
                fontFamily: 'var(--font-heading)',
                fontSize: '1.45rem',
                fontWeight: 900,
                letterSpacing: '-0.5px',
                color: 'var(--ink)',
              }}
            >
              {APP_NAME}
            </span>
          </Link>

          {/* Location Pill */}
          {isCustomerOrGuest && (
            <button
              type="button"
              onClick={onOpenAddressModal}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 14px',
                borderRadius: 'var(--radius-pill)',
                background: 'var(--bg)',
                border: '1px solid var(--border)',
                color: 'var(--ink)',
                cursor: 'pointer',
                maxWidth: '260px',
                transition: 'all 0.15s ease',
              }}
              title="Change Delivery Location"
            >
              <MapPin size={15} color="var(--primary)" style={{ flexShrink: 0 }} />
              <span
                style={{
                  fontSize: '0.85rem',
                  fontWeight: 600,
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                }}
              >
                {userAddress}
              </span>
              <ChevronDown size={14} color="var(--muted)" style={{ flexShrink: 0 }} />
            </button>
          )}
        </div>

        {/* Right: Actions */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
          {/* Restaurant Owner Dashboard Button */}
          {user?.role === 'RESTAURANT_OWNER' && (
            <Link
              to="/owner"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 14px',
                borderRadius: 'var(--radius-pill)',
                backgroundColor: 'var(--primary)',
                color: '#FFFFFF',
                fontSize: '0.85rem',
                fontWeight: 700,
                textDecoration: 'none',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <Store size={16} />
              <span>Partner Dashboard</span>
            </Link>
          )}

          {/* Desktop Search */}
          {isCustomerOrGuest && (
            <Link
              to="/search"
              style={{
                display: 'none',
                alignItems: 'center',
                gap: '8px',
                padding: '8px 16px',
                borderRadius: 'var(--radius-pill)',
                background: 'var(--bg)',
                border: '1px solid var(--border)',
                color: 'var(--muted)',
                fontSize: '0.88rem',
              }}
              className="desktop-search-pill"
            >
              <Search size={16} />
              <span>Search dishes & places...</span>
            </Link>
          )}

          {/* Offers Link */}
          {isCustomerOrGuest && (
            <Link
              to="/offers"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                borderRadius: 'var(--radius-pill)',
                color: 'var(--ink)',
                fontSize: '0.9rem',
                fontWeight: 600,
              }}
            >
              <Tag size={16} color="var(--primary)" />
              <span className="hide-on-mobile">Offers</span>
            </Link>
          )}

          {/* Notifications Bell */}
          {user && (
            <button
              type="button"
              onClick={() => {
                setNotifOpen(true);
                fetchNotifications();
              }}
              style={{
                position: 'relative',
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                padding: 8,
                color: 'var(--ink)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
              aria-label="Notifications"
            >
              <Bell size={20} />
              {unreadCount > 0 && (
                <span
                  style={{
                    position: 'absolute',
                    top: 4,
                    right: 4,
                    backgroundColor: 'var(--danger)',
                    color: '#fff',
                    borderRadius: '50%',
                    width: 16,
                    height: 16,
                    fontSize: '0.65rem',
                    fontWeight: 800,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
            </button>
          )}

          {/* Dark Mode Toggle */}
          <IconButton
            icon={theme === 'dark' ? Sun : Moon}
            variant="ghost"
            size="md"
            onClick={toggleTheme}
            ariaLabel="Toggle theme"
          />

          {/* Cart Icon with Animated Badge */}
          {isCustomerOrGuest && (
            <Link
              to="/cart"
              style={{
                position: 'relative',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                width: 40,
                height: 40,
                borderRadius: '50%',
                background: itemCount > 0 ? 'var(--primary-light)' : 'transparent',
                color: itemCount > 0 ? 'var(--primary)' : 'var(--ink)',
                transition: 'all 0.15s ease',
              }}
            >
              <ShoppingBag size={20} />
              <AnimatePresence>
                {itemCount > 0 && (
                  <motion.span
                    key="cart-badge"
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    exit={{ scale: 0 }}
                    style={{
                      position: 'absolute',
                      top: 4,
                      right: 4,
                      background: 'var(--primary)',
                      color: '#FFFFFF',
                      fontSize: '0.72rem',
                      fontWeight: 700,
                      borderRadius: 999,
                      minWidth: 18,
                      height: 18,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      padding: '0 4px',
                    }}
                  >
                    {itemCount}
                  </motion.span>
                )}
              </AnimatePresence>
            </Link>
          )}

          {/* User Profile / Menu */}
          {user ? (
            <div style={{ position: 'relative' }}>
              <button
                type="button"
                onClick={() => setProfileOpen(!profileOpen)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  padding: '4px 8px 4px 4px',
                  borderRadius: 'var(--radius-pill)',
                  border: '1px solid var(--border)',
                  background: 'var(--surface)',
                  cursor: 'pointer',
                }}
              >
                <div
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: '50%',
                    background: 'var(--primary-light)',
                    color: 'var(--primary)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 700,
                    fontSize: '0.85rem',
                  }}
                >
                  {user.username.slice(0, 2).toUpperCase()}
                </div>
                <span style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--ink)' }} className="hide-on-mobile">
                  {user.username}
                </span>
                <ChevronDown size={14} color="var(--muted)" />
              </button>

              <AnimatePresence>
                {profileOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 10, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 10, scale: 0.95 }}
                    style={{
                      position: 'absolute',
                      right: 0,
                      top: '115%',
                      width: 210,
                      background: 'var(--surface)',
                      borderRadius: 'var(--radius-md)',
                      boxShadow: 'var(--shadow-md)',
                      border: '1px solid var(--border)',
                      padding: '6px',
                      zIndex: 100,
                    }}
                  >
                    {user.role === 'CUSTOMER' && (
                      <>
                        <Link
                          to="/profile"
                          onClick={() => setProfileOpen(false)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            padding: '10px 12px',
                            borderRadius: 'var(--radius-sm)',
                            color: 'var(--ink)',
                            fontSize: '0.88rem',
                          }}
                        >
                          <UserIcon size={16} /> Profile
                        </Link>
                        <Link
                          to="/wallet"
                          onClick={() => setProfileOpen(false)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            padding: '10px 12px',
                            borderRadius: 'var(--radius-sm)',
                            color: 'var(--ink)',
                            fontSize: '0.88rem',
                          }}
                        >
                          <Wallet size={16} color="var(--primary)" /> FoodZo Wallet
                        </Link>
                        <Link
                          to="/orders"
                          onClick={() => setProfileOpen(false)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            padding: '10px 12px',
                            borderRadius: 'var(--radius-sm)',
                            color: 'var(--ink)',
                            fontSize: '0.88rem',
                          }}
                        >
                          <ShoppingBag size={16} /> My Orders
                        </Link>
                        <Link
                          to="/favorites"
                          onClick={() => setProfileOpen(false)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            padding: '10px 12px',
                            borderRadius: 'var(--radius-sm)',
                            color: 'var(--ink)',
                            fontSize: '0.88rem',
                          }}
                        >
                          <Heart size={16} /> Favorites
                        </Link>
                      </>
                    )}

                    {user.role === 'RESTAURANT_OWNER' && (
                      <Link
                        to="/owner"
                        onClick={() => setProfileOpen(false)}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '10px',
                          padding: '10px 12px',
                          borderRadius: 'var(--radius-sm)',
                          color: 'var(--primary)',
                          fontWeight: 700,
                          fontSize: '0.88rem',
                          backgroundColor: 'rgba(255,107,53,0.08)',
                        }}
                      >
                        <Store size={16} /> Partner Portal
                      </Link>
                    )}

                    {isRider && (
                      <Link
                        to="/delivery"
                        onClick={() => setProfileOpen(false)}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '10px',
                          padding: '10px 12px',
                          borderRadius: 'var(--radius-sm)',
                          color: 'var(--primary)',
                          fontWeight: 700,
                          fontSize: '0.88rem',
                          backgroundColor: 'rgba(255,107,53,0.08)',
                        }}
                      >
                        <Bike size={16} /> Rider Dashboard
                      </Link>
                    )}

                    {user.role === 'SUPER_ADMIN' && (
                      <Link
                        to="/superadmin"
                        onClick={() => setProfileOpen(false)}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '10px',
                          padding: '10px 12px',
                          borderRadius: 'var(--radius-sm)',
                          color: '#0B2A5B',
                          fontWeight: 700,
                          fontSize: '0.88rem',
                          backgroundColor: 'rgba(11,42,91,0.08)',
                        }}
                      >
                        <Shield size={16} /> Super Admin Panel
                      </Link>
                    )}

                    <div style={{ height: 1, background: 'var(--border)', margin: '4px 0' }} />
                    <button
                      type="button"
                      onClick={handleLogout}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '10px',
                        width: '100%',
                        padding: '10px 12px',
                        borderRadius: 'var(--radius-sm)',
                        color: 'var(--danger)',
                        fontSize: '0.88rem',
                        fontWeight: 600,
                        cursor: 'pointer',
                        border: 'none',
                        background: 'transparent',
                        textAlign: 'left',
                      }}
                    >
                      <LogOut size={16} /> Sign out
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ) : (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Link
                to="/login"
                style={{
                  padding: '8px 16px',
                  borderRadius: 'var(--radius-pill)',
                  fontSize: '0.9rem',
                  fontWeight: 600,
                  color: 'var(--ink)',
                }}
              >
                Sign In
              </Link>
              <Link
                to="/register"
                style={{
                  padding: '8px 18px',
                  borderRadius: 'var(--radius-pill)',
                  background: 'var(--primary)',
                  color: '#FFFFFF',
                  fontSize: '0.9rem',
                  fontWeight: 700,
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                Sign Up
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Notifications Drawer */}
      <Drawer
        isOpen={notifOpen}
        onClose={() => setNotifOpen(false)}
        title="Notifications"
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
              {unreadCount} unread
            </span>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={handleMarkAllRead}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--primary)',
                  fontSize: '0.82rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                }}
              >
                <CheckCheck size={14} /> Mark all read
              </button>
            )}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {notifications.length === 0 ? (
              <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.88rem' }}>
                No notifications right now.
              </div>
            ) : (
              notifications.map((n) => (
                <div
                  key={n.id}
                  style={{
                    padding: '0.85rem',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid var(--border)',
                    backgroundColor: n.is_read ? 'var(--surface)' : 'rgba(255,107,53,0.06)',
                  }}
                >
                  <div style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 2 }}>{n.title}</div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--muted)', lineHeight: 1.4 }}>{n.body}</div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: 6 }}>
                    {new Date(n.created_at).toLocaleString()}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </Drawer>

      <style>{`
        @media (min-width: 768px) {
          .desktop-search-pill { display: flex !important; }
        }
        @media (max-width: 640px) {
          .hide-on-mobile { display: none !important; }
        }
      `}</style>
    </header>
  );
}
