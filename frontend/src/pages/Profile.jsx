import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import {
  User, Phone, Mail, MapPin, Moon, Sun, LogOut,
  ShoppingBag, Shield, CheckCircle2, Bell, Smartphone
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
  const [smsNotificationsEnabled, setSmsNotificationsEnabled] = useState(true);
  const [emailNotificationsEnabled, setEmailNotificationsEnabled] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get('profile/').then((res) => {
      setFullName(res.data.full_name || '');
      setPhone(res.data.phone || '');
      if (res.data.sms_notifications_enabled !== undefined) {
        setSmsNotificationsEnabled(res.data.sms_notifications_enabled);
      }
      if (res.data.email_notifications_enabled !== undefined) {
        setEmailNotificationsEnabled(res.data.email_notifications_enabled);
      }
    }).catch(() => {});
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch('profile/', {
        full_name: fullName,
        phone,
        sms_notifications_enabled: smsNotificationsEnabled,
        email_notifications_enabled: emailNotificationsEnabled,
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

      {/* Notification Preferences Card */}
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
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: '0.75rem' }}>
          <Bell size={20} color="var(--primary)" />
          <h3 style={{ fontSize: '1.1rem', margin: 0 }}>Notification Preferences</h3>
        </div>
        <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: '0 0 1.25rem' }}>
          Control real-time order tracking alerts sent to your phone and email inbox.
        </p>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', marginBottom: '1.25rem' }}>
          {/* SMS Updates Toggle */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0.85rem 1rem',
              backgroundColor: 'var(--bg)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <Smartphone size={18} color="var(--primary)" />
              <div>
                <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>SMS Text Notifications</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                  Receive SMS updates on order placed, kitchen prep, and arrival.
                </div>
              </div>
            </div>
            <Toggle
              id="profile-sms-toggle"
              checked={smsNotificationsEnabled}
              onChange={() => setSmsNotificationsEnabled(!smsNotificationsEnabled)}
            />
          </div>

          {/* Email Updates Toggle */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0.85rem 1rem',
              backgroundColor: 'var(--bg)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <Mail size={18} color="var(--primary)" />
              <div>
                <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>Email Receipts & Alerts</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                  Receive itemized receipts and order progress in your email.
                </div>
              </div>
            </div>
            <Toggle
              id="profile-email-toggle"
              checked={emailNotificationsEnabled}
              onChange={() => setEmailNotificationsEnabled(!emailNotificationsEnabled)}
            />
          </div>
        </div>

        {/* Security OTP Policy Disclaimer */}
        <div
          style={{
            backgroundColor: 'rgba(59, 130, 246, 0.08)',
            border: '1px solid rgba(59, 130, 246, 0.25)',
            borderRadius: 'var(--radius-md)',
            padding: '0.75rem 1rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: 10,
          }}
        >
          <Shield size={18} color="#2563EB" style={{ flexShrink: 0, marginTop: 2 }} />
          <p style={{ margin: 0, fontSize: '0.78rem', color: 'var(--ink)', lineHeight: 1.45 }}>
            <strong>Security Notice:</strong> Essential security codes (like delivery verification PINs)
            are always sent to your phone and email even if marketing & status alerts are turned off.
          </p>
        </div>

        <div style={{ marginTop: '1.25rem' }}>
          <Button variant="secondary" size="sm" onClick={handleSave} loading={saving}>
            Save Preferences
          </Button>
        </div>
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

