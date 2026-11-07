import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import {
  User, Phone, Mail, MapPin, Moon, Sun, LogOut,
  ShoppingBag, Shield, CheckCircle2
} from 'lucide-react';
import api from '../api';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import Button from '../components/ui/Button';
import Toggle from '../components/ui/Toggle';
import toast from 'react-hot-toast';

export default function Profile() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get('profile/').then((res) => {
      setFullName(res.data.full_name || '');
      setPhone(res.data.phone || '');
    }).catch(() => {});
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch('profile/', {
        full_name: fullName,
        phone,
      });
      toast.success('Profile updated successfully!');
    } catch {
      toast.error('Could not save profile');
    } finally {
      setSaving(false);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div style={{ maxWidth: 580, margin: '0 auto', paddingBottom: '6rem' }}>
      <h1 style={{ fontSize: '1.75rem', marginBottom: '1.5rem' }}>My Profile</h1>

      {/* Avatar Header Card */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          padding: '1.5rem',
          display: 'flex',
          alignItems: 'center',
          gap: 16,
          marginBottom: '1.5rem',
        }}
      >
        <div
          style={{
            width: 64,
            height: 64,
            borderRadius: '50%',
            background: 'var(--primary)',
            color: '#FFFFFF',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '1.6rem',
            fontWeight: 800,
          }}
        >
          {user?.username?.slice(0, 2).toUpperCase()}
        </div>
        <div>
          <h2 style={{ fontSize: '1.25rem' }}>{fullName || user?.username}</h2>
          <span style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
            Role: <strong>{user?.role}</strong>
          </span>
        </div>
      </div>

      {/* Profile Form Card */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          padding: '1.5rem',
          marginBottom: '1.5rem',
        }}
      >
        <h3 style={{ fontSize: '1.1rem', marginBottom: '1rem' }}>Personal Information</h3>

        <form onSubmit={handleSave}>
          <div style={{ marginBottom: '1rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              Full Name
            </label>
            <input
              type="text"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Enter your name"
            />
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              Username
            </label>
            <input type="text" value={user?.username || ''} disabled style={{ opacity: 0.7 }} />
          </div>

          <div style={{ marginBottom: '1.5rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              Phone Number
            </label>
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="e.g. 9876543210"
            />
          </div>

          <Button variant="primary" type="submit" loading={saving}>
            Save Changes
          </Button>
        </form>
      </div>

      {/* Account Settings / Quick Links Card */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          overflow: 'hidden',
          marginBottom: '1.5rem',
        }}
      >
        <Link
          to="/addresses"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '1rem 1.25rem',
            borderBottom: '1px solid var(--border)',
            color: 'var(--ink)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <MapPin size={18} color="var(--primary)" />
            <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>Manage Saved Addresses</span>
          </div>
          <span>→</span>
        </Link>

        <Link
          to="/orders"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '1rem 1.25rem',
            borderBottom: '1px solid var(--border)',
            color: 'var(--ink)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <ShoppingBag size={18} color="var(--primary)" />
            <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>Order History</span>
          </div>
          <span>→</span>
        </Link>

        {/* Dark Mode Switch Row */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '1rem 1.25rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {theme === 'dark' ? <Moon size={18} color="var(--primary)" /> : <Sun size={18} color="var(--primary)" />}
            <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>Dark Theme</span>
          </div>
          <Toggle
            id="profile-theme-toggle"
            checked={theme === 'dark'}
            onChange={toggleTheme}
          />
        </div>
      </div>

      {/* Logout Button */}
      <Button
        variant="danger"
        size="lg"
        fullWidth
        icon={LogOut}
        onClick={handleLogout}
      >
        Sign Out of FoodZo
      </Button>
    </div>
  );
}

