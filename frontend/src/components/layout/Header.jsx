import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  MapPin, Search, ShoppingBag, Sun, Moon, User as UserIcon,
  LogOut, Heart, Tag, ChevronDown
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';
import { useTheme } from '../../context/ThemeContext';
import { APP_NAME } from '../../config';
import IconButton from '../ui/IconButton';

export default function Header({ userAddress = 'Chennai, TN', onOpenAddressModal }) {
  const { user, logout } = useAuth();
  const { itemCount } = useCart();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [profileOpen, setProfileOpen] = useState(false);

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
                d="M50 25C48 25 46.5 26.5 46.5 28.5V36.5C46.5 38.5 48 40 50 40C52 40 53.5 38.5 53.5 36.5V28.5C53.5 26.5 52 25 50 25Z"
                fill="#FFFFFF"
              />
              <path
                d="M25 70H75C76.5 70 77.5 71.5 77 73C75 79 63 81 50 81C37 81 25 79 23 73C22.5 71.5 23.5 70 25 70Z"
                fill="#FFFFFF"
              />
              <circle cx="50" cy="53" r="5" fill="#FF6B35" />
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
                fontSize: '1.5rem',
                fontWeight: 800,
                color: 'var(--primary)',
                letterSpacing: '-0.5px',
              }}
            >
              {APP_NAME}
            </span>
          </Link>

          {/* Location Pill */}
          {user?.role !== 'DELIVERY' && (
            <button
              type="button"
              onClick={onOpenAddressModal}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                borderRadius: 'var(--radius-pill)',
                background: 'var(--bg)',
                border: '1px solid var(--border)',
                color: 'var(--ink)',
                fontSize: '0.85rem',
                fontWeight: 600,
                cursor: 'pointer',
                maxWidth: 220,
              }}
              title="Change Delivery Location"
            >
              <MapPin size={16} color="var(--primary)" />
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {userAddress}
              </span>
              <ChevronDown size={14} color="var(--muted)" />
            </button>
          )}
        </div>

        {/* Right: Actions */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
          {/* Desktop Search */}
          {user?.role !== 'DELIVERY' && (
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
          {user?.role !== 'DELIVERY' && (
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

          {/* Dark Mode Toggle */}
          <IconButton
            icon={theme === 'dark' ? Sun : Moon}
            variant="ghost"
            size="md"
            onClick={toggleTheme}
            ariaLabel="Toggle theme"
          />

          {/* Cart Icon with Animated Badge */}
          {user?.role !== 'DELIVERY' && (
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
                      width: 200,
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

                    {user.role === 'DELIVERY' && (
                      <Link
                        to="/delivery"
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
                        Dashboard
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
                      }}
                    >
                      <LogOut size={16} /> Logout
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: '8px' }}>
              <Link
                to="/login"
                style={{
                  padding: '6px 14px',
                  borderRadius: 'var(--radius-pill)',
                  fontSize: '0.88rem',
                  fontWeight: 600,
                  color: 'var(--ink)',
                  border: '1px solid var(--border)',
                }}
              >
                Sign In
              </Link>
              <Link
                to="/register"
                style={{
                  padding: '6px 16px',
                  borderRadius: 'var(--radius-pill)',
                  fontSize: '0.88rem',
                  fontWeight: 600,
                  background: 'var(--primary)',
                  color: '#FFFFFF',
                }}
              >
                Sign Up
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

