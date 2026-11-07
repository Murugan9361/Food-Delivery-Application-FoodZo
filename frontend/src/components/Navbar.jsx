import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useCart } from '../context/CartContext';

export default function Navbar() {
  const { user, logout } = useAuth();
  const { itemCount } = useCart();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <nav className="navbar">
      <div className="navbar-inner">
        <Link to="/" className="navbar-brand">🍛 FoodRush</Link>
        <div className="navbar-links">
          {!user && (
            <>
              <Link to="/login">Login</Link>
              <Link to="/register">Register</Link>
            </>
          )}
          {user?.role === 'CUSTOMER' && (
            <>
              <Link to="/">Home</Link>
              <Link to="/cart">
                Cart {itemCount > 0 && <span className="cart-badge">{itemCount}</span>}
              </Link>
              <Link to="/orders">My Orders</Link>
              <button onClick={handleLogout}>Logout</button>
            </>
          )}
          {user?.role === 'DELIVERY' && (
            <>
              <Link to="/delivery">Dashboard</Link>
              <button onClick={handleLogout}>Logout</button>
            </>
          )}
          {user?.role === 'ADMIN' && (
            <button onClick={handleLogout}>Logout</button>
          )}
        </div>
      </div>
    </nav>
  );
}

