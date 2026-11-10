import React from 'react';
import { NavLink } from 'react-router-dom';
import { Home, Search, ShoppingBag, Clock, User } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useCart } from '../../context/CartContext';

export default function BottomNav() {
  const { user } = useAuth();
  const { itemCount } = useCart();

  if (user?.role === 'DELIVERY' || user?.role === 'RIDER' || user?.role === 'RESTAURANT_OWNER' || user?.role === 'SUPER_ADMIN') return null;

  const navItems = [
    { to: '/', label: 'Home', icon: Home },
    { to: '/search', label: 'Search', icon: Search },
    { to: '/cart', label: 'Cart', icon: ShoppingBag, badge: itemCount },
    { to: '/orders', label: 'Orders', icon: Clock },
    { to: user ? '/profile' : '/login', label: user ? 'Profile' : 'Login', icon: User },
  ];

  return (
    <nav
      style={{
        position: 'fixed',
        bottom: 0,
        left: 0,
        right: 0,
        height: 'var(--bottom-nav-height)',
        background: 'var(--surface)',
        borderTop: '1px solid var(--border)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-around',
        zIndex: 50,
        boxShadow: '0 -2px 10px rgba(0,0,0,0.05)',
      }}
      className="mobile-bottom-nav"
    >
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            style={({ isActive }) => ({
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              position: 'relative',
              gap: '2px',
              color: isActive ? 'var(--primary)' : 'var(--muted)',
              fontSize: '0.72rem',
              fontWeight: isActive ? 700 : 500,
              padding: '6px 12px',
            })}
          >
            <div style={{ position: 'relative' }}>
              <Icon size={20} strokeWidth={2.2} />
              {item.badge > 0 && (
                <span
                  style={{
                    position: 'absolute',
                    top: -4,
                    right: -8,
                    background: 'var(--primary)',
                    color: '#FFFFFF',
                    fontSize: '0.65rem',
                    fontWeight: 700,
                    borderRadius: 999,
                    minWidth: 15,
                    height: 15,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    padding: '0 3px',
                  }}
                >
                  {item.badge}
                </span>
              )}
            </div>
            <span>{item.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
}

