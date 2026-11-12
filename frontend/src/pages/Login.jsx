import React, { useState } from 'react';
import { useNavigate, Link, useLocation } from 'react-router-dom';
import { Lock, User, ArrowRight, ShieldCheck, Sparkles, Mail, RefreshCw } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { APP_NAME } from '../config';
import api from '../api';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import OtpInput from '../components/OtpInput';
import toast from 'react-hot-toast';

export default function Login() {
  const [form, setForm] = useState({ username: '', password: '' });
  const [loading, setLoading] = useState(false);
  const [unverifiedModal, setUnverifiedModal] = useState(false);
  const [unverifiedEmail, setUnverifiedEmail] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [verifyingOtp, setVerifyingOtp] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const redirectUrl = new URLSearchParams(location.search).get('redirect') || '';

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user = await login(form.username, form.password);
      toast.success(`Welcome back, ${user.username}!`);
      if (user.role === 'SUPER_ADMIN') {
        navigate('/superadmin');
      } else if (user.role === 'RIDER' || user.role === 'DELIVERY') {
        navigate('/delivery');
      } else if (user.role === 'RESTAURANT_OWNER') {
        navigate('/owner');
      } else if (redirectUrl) {
        navigate(`/${redirectUrl}`);
      } else {
        navigate('/');
      }
    } catch (err) {
      const data = err.response?.data;
      if (data?.code === 'EMAIL_NOT_VERIFIED') {
        setUnverifiedEmail(data.email || '');
        setUnverifiedModal(true);
        if (data?.dev_otp) {
          toast.success(`[DEV MODE] OTP: ${data.dev_otp}`, { duration: 10000 });
          setOtpCode(data.dev_otp);
        } else {
          toast.error('Email not verified. Please enter the OTP sent to your email.');
        }
      } else {
        toast.error(data?.detail || 'Invalid username or password');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (codeToVerify) => {
    const finalOtp = codeToVerify || otpCode;
    if (finalOtp.length !== 6) {
      toast.error('Please enter all 6 digits of the OTP.');
      return;
    }

    setVerifyingOtp(true);
    try {
      const res = await api.post('auth/verify-email/', {
        email: unverifiedEmail,
        otp: finalOtp,
      });

      localStorage.setItem('access', res.data.access);
      localStorage.setItem('refresh', res.data.refresh);
      toast.success('Email verified! You are now logged in.');
      setUnverifiedModal(false);

      const userRole = res.data.role;
      if (userRole === 'RIDER' || userRole === 'DELIVERY') {
        navigate('/delivery');
      } else if (userRole === 'RESTAURANT_OWNER') {
        navigate('/owner');
      } else {
        navigate('/');
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Invalid or expired OTP.');
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleResendOtp = async () => {
    if (cooldown > 0) return;
    try {
      const res = await api.post('auth/resend-otp/', { email: unverifiedEmail });
      if (res.data?.dev_otp) {
        toast.success(`[DEV MODE] OTP: ${res.data.dev_otp}`, { duration: 8000 });
        setOtpCode(res.data.dev_otp);
      } else {
        toast.success('A new OTP has been sent to your email.');
      }
      setCooldown(60);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not resend OTP.');
    }
  };

  const fillDemo = (u, p) => {
    setForm({ username: u, password: p });
  };

  return (
    <div style={{ maxWidth: 440, margin: '2.5rem auto', padding: '0 1rem' }}>
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-md)',
          padding: '2rem',
        }}
      >
        <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
          <h1 style={{ fontSize: '1.75rem', color: 'var(--ink)', marginBottom: '0.25rem' }}>
            Welcome back
          </h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
            Sign in to your {APP_NAME} account
          </p>
        </div>

        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: '1.25rem' }}>
            <label
              htmlFor="username"
              style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: '6px' }}
            >
              Username
            </label>
            <div style={{ position: 'relative' }}>
              <User
                size={18}
                style={{ position: 'absolute', left: 12, top: 12, color: 'var(--muted)' }}
              />
              <input
                id="username"
                type="text"
                required
                value={form.username}
                onChange={(e) => setForm({ ...form, username: e.target.value })}
                placeholder="Enter your username"
                style={{
                  width: '100%',
                  padding: '10px 12px 10px 38px',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border)',
                  background: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.95rem',
                }}
              />
            </div>
          </div>

          <div style={{ marginBottom: '1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '6px' }}>
              <label
                htmlFor="password"
                style={{ fontSize: '0.85rem', fontWeight: 600 }}
              >
                Password
              </label>
            </div>
            <div style={{ position: 'relative' }}>
              <Lock
                size={18}
                style={{ position: 'absolute', left: 12, top: 12, color: 'var(--muted)' }}
              />
              <input
                id="password"
                type="password"
                required
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                placeholder="Enter your password"
                style={{
                  width: '100%',
                  padding: '10px 12px 10px 38px',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border)',
                  background: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.95rem',
                }}
              />
            </div>
          </div>

          <Button
            type="submit"
            variant="primary"
            loading={loading}
            style={{ width: '100%', padding: '12px', fontSize: '0.95rem' }}
          >
            Sign In <ArrowRight size={16} />
          </Button>
        </form>

        <div style={{ textAlign: 'center', marginTop: '1.5rem', fontSize: '0.88rem', color: 'var(--muted)' }}>
          Don't have an account?{' '}
          <Link to="/register" style={{ color: 'var(--primary)', fontWeight: 600 }}>
            Sign up
          </Link>
        </div>

        {/* Demo Accounts */}
        <div
          style={{
            marginTop: '2rem',
            paddingTop: '1.5rem',
            borderTop: '1px solid var(--border)',
          }}
        >
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '0.78rem',
              fontWeight: 700,
              color: 'var(--muted)',
              marginBottom: '10px',
              textTransform: 'uppercase',
              letterSpacing: '0.5px',
            }}
          >
            <Sparkles size={14} color="var(--primary)" />
            <span>Demo Accounts (click to fill)</span>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(4, 1fr)',
              gap: '6px',
            }}
          >
            <button
              type="button"
              onClick={() => fillDemo('superadmin', 'admin1234')}
              style={{
                padding: '8px 4px',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border)',
                background: 'var(--bg)',
                fontSize: '0.8rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              🛡️ Admin
            </button>
            <button
              type="button"
              onClick={() => fillDemo('demo', 'demo1234')}
              style={{
                padding: '8px 4px',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border)',
                background: 'var(--bg)',
                fontSize: '0.8rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              👤 Customer
            </button>
            <button
              type="button"
              onClick={() => fillDemo('owner1', 'owner1234')}
              style={{
                padding: '8px 4px',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border)',
                background: 'rgba(255,107,53,0.08)',
                color: 'var(--primary)',
                fontSize: '0.8rem',
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              🏪 Partner
            </button>
            <button
              type="button"
              onClick={() => fillDemo('rider1', 'rider1234')}
              style={{
                padding: '8px 4px',
                borderRadius: 'var(--radius-sm)',
                border: '1px solid var(--border)',
                background: 'var(--bg)',
                fontSize: '0.8rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              🚴 Rider
            </button>
          </div>
        </div>
      </div>

      {/* Unverified Email OTP Verification Modal */}
      <Modal
        isOpen={unverifiedModal}
        onClose={() => setUnverifiedModal(false)}
        title="Email Verification Required"
        maxWidth="440px"
      >
        <div style={{ textAlign: 'center', padding: '0.5rem 0' }}>
          <div
            style={{
              width: 50,
              height: 50,
              borderRadius: '50%',
              background: 'rgba(255,107,53,0.12)',
              color: 'var(--primary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 1rem',
            }}
          >
            <Mail size={24} />
          </div>
          <p style={{ fontSize: '0.9rem', color: 'var(--muted)', marginBottom: '1.25rem' }}>
            Your account email <strong>{unverifiedEmail}</strong> has not been verified yet. Enter the 6-digit OTP sent to your inbox:
          </p>

          <OtpInput
            length={6}
            value={otpCode}
            onChange={setOtpCode}
            onComplete={handleVerifyOtp}
            disabled={verifyingOtp}
          />

          <Button
            type="button"
            variant="primary"
            loading={verifyingOtp}
            onClick={() => handleVerifyOtp()}
            style={{ width: '100%', marginTop: '1rem', padding: '10px' }}
          >
            Verify & Sign In
          </Button>

          <div style={{ marginTop: '1rem', fontSize: '0.82rem' }}>
            {cooldown > 0 ? (
              <span style={{ color: 'var(--muted)' }}>Resend in <strong>{cooldown}s</strong></span>
            ) : (
              <button
                type="button"
                onClick={handleResendOtp}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--primary)',
                  fontWeight: 700,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <RefreshCw size={13} /> Resend OTP
              </button>
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
