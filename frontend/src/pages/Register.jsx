import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import {
  User, Mail, Phone, Lock, Bike, ShoppingBag, Store,
  Eye, EyeOff, ShieldCheck, CheckCircle2, AlertCircle, RefreshCw
} from 'lucide-react';
import api from '../api';
import { useAuth } from '../context/AuthContext';
import { APP_NAME } from '../config';
import Button from '../components/ui/Button';
import OtpInput from '../components/OtpInput';
import toast from 'react-hot-toast';

export default function Register() {
  const [form, setForm] = useState({
    full_name: '',
    username: '',
    email: '',
    phone: '',
    password: '',
    confirm_password: '',
    role: 'CUSTOMER',
    date_of_birth: '',
    // Rider fields
    vehicle_type: 'Bike',
    vehicle_number: '',
    emergency_contact: '',
    // Restaurant Owner fields
    restaurant_name: '',
    restaurant_cuisine: '',
    restaurant_address: '',
    fssai_number: '',
    gstin_number: '',
    lat: 13.0827,
    lng: 80.2707,
    // Anti-bot
    honeypot: '',
  });

  const [errors, setErrors] = useState({});
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [availChecking, setAvailChecking] = useState({ username: false, email: false, phone: false });
  const [availStatus, setAvailStatus] = useState({ username: null, email: null, phone: null });

  // OTP Verification Step
  const [step, setStep] = useState('REGISTER'); // 'REGISTER' | 'OTP'
  const [otpValue, setOtpValue] = useState('');
  const [verifyingOtp, setVerifyingOtp] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  const { login } = useAuth();
  const navigate = useNavigate();

  // Cooldown countdown
  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => setCooldown((c) => c - 1), 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  // Debounced availability check for username
  useEffect(() => {
    if (!form.username || form.username.length < 3) {
      setAvailStatus((s) => ({ ...s, username: null }));
      return;
    }
    const timer = setTimeout(async () => {
      setAvailChecking((c) => ({ ...c, username: true }));
      try {
        const res = await api.get(`auth/check-availability/?type=username&value=${encodeURIComponent(form.username)}`);
        setAvailStatus((s) => ({ ...s, username: res.data.available ? 'AVAILABLE' : res.data.reason }));
      } catch {
        setAvailStatus((s) => ({ ...s, username: null }));
      } finally {
        setAvailChecking((c) => ({ ...c, username: false }));
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [form.username]);

  // Debounced availability check for email
  useEffect(() => {
    if (!form.email || !form.email.includes('@')) {
      setAvailStatus((s) => ({ ...s, email: null }));
      return;
    }
    const timer = setTimeout(async () => {
      setAvailChecking((c) => ({ ...c, email: true }));
      try {
        const res = await api.get(`auth/check-availability/?type=email&value=${encodeURIComponent(form.email)}`);
        setAvailStatus((s) => ({ ...s, email: res.data.available ? 'AVAILABLE' : res.data.reason }));
      } catch {
        setAvailStatus((s) => ({ ...s, email: null }));
      } finally {
        setAvailChecking((c) => ({ ...c, email: false }));
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [form.email]);

  // Debounced availability check for phone
  useEffect(() => {
    const rawDigits = form.phone ? form.phone.replace(/\D/g, '') : '';
    if (rawDigits.length !== 10) {
      setAvailStatus((s) => ({ ...s, phone: null }));
      return;
    }
    const timer = setTimeout(async () => {
      setAvailChecking((c) => ({ ...c, phone: true }));
      try {
        const res = await api.get(`auth/check-availability/?type=phone&value=${encodeURIComponent(rawDigits)}`);
        setAvailStatus((s) => ({ ...s, phone: res.data.available ? 'AVAILABLE' : res.data.reason }));
      } catch {
        setAvailStatus((s) => ({ ...s, phone: null }));
      } finally {
        setAvailChecking((c) => ({ ...c, phone: false }));
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [form.phone]);

  // Password strength calculator
  const getPasswordStrength = (pw) => {
    if (!pw) return { score: 0, label: 'Empty', color: 'var(--border)' };
    let score = 0;
    if (pw.length >= 8) score++;
    if (/[A-Z]/.test(pw)) score++;
    if (/[a-z]/.test(pw)) score++;
    if (/\d/.test(pw)) score++;
    if (/[!@#$%^&*(),.?":{}|<>]/.test(pw)) score++;

    if (score <= 2) return { score: 1, label: 'Weak', color: 'var(--danger)' };
    if (score <= 4) return { score: 2, label: 'Fair', color: 'var(--warning)' };
    return { score: 3, label: 'Strong', color: 'var(--success)' };
  };

  const pwStrength = getPasswordStrength(form.password);

  const validateForm = () => {
    const errs = {};
    if (!form.full_name || form.full_name.length < 2) {
      errs.full_name = 'Full name must be at least 2 characters.';
    }
    if (!form.username || form.username.length < 3) {
      errs.username = 'Username must be at least 3 characters.';
    }
    if (!form.email || !form.email.includes('@')) {
      errs.email = 'Valid email is required.';
    }
    if (!form.phone || form.phone.replace(/\D/g, '').length < 10) {
      errs.phone = '10-digit Indian mobile number is required.';
    }
    if (pwStrength.score < 2) {
      errs.password = 'Password must be at least 8 chars with uppercase, lowercase, digit, and symbol.';
    }
    if (form.password !== form.confirm_password) {
      errs.confirm_password = 'Passwords do not match.';
    }
    if (form.role === 'RESTAURANT_OWNER') {
      if (!form.restaurant_name) errs.restaurant_name = 'Restaurant name is required.';
      if (!form.restaurant_address) errs.restaurant_address = 'Address is required.';
    }
    setErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    if (!validateForm()) {
      toast.error('Please resolve the errors highlighted below.');
      return;
    }

    setLoading(true);
    try {
      const payload = { ...form };
      if (!payload.date_of_birth) delete payload.date_of_birth;
      if (!payload.fssai_number) delete payload.fssai_number;
      if (!payload.gstin_number) delete payload.gstin_number;
      if (!payload.emergency_contact) delete payload.emergency_contact;
      if (!payload.vehicle_number) delete payload.vehicle_number;
      if (!payload.restaurant_cuisine) delete payload.restaurant_cuisine;
      const res = await api.post('auth/register/', payload);
      if (res.data?.dev_otp) {
        toast.success(`[DEV MODE] OTP: ${res.data.dev_otp}`, { duration: 8000 });
        setOtpValue(res.data.dev_otp);
      } else {
        toast.success(res.data.message || 'OTP sent! Please check your email inbox.');
      }
      setStep('OTP');
      setCooldown(60);
    } catch (err) {
      const d = err.response?.data;
      if (typeof d === 'object' && d !== null) {
        const errSource = d.errors && typeof d.errors === 'object' ? d.errors : d;
        const fieldErrs = {};
        Object.entries(errSource).forEach(([k, v]) => {
          if (k !== 'code' && k !== 'details') {
            fieldErrs[k] = Array.isArray(v) ? v[0] : String(v);
          }
        });
        setErrors(fieldErrs);
        const firstMsg = Object.values(fieldErrs)[0] || 'Registration failed.';
        toast.error(firstMsg);

        // Move focus to first invalid input field
        const firstKey = Object.keys(fieldErrs)[0];
        if (firstKey) {
          setTimeout(() => {
            const inputEl = document.querySelector(`input[name="${firstKey}"]`);
            if (inputEl) inputEl.focus();
          }, 50);
        }
      } else {
        toast.error('Registration failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (codeToVerify) => {
    const finalOtp = codeToVerify || otpValue;
    if (finalOtp.length !== 6) {
      toast.error('Please enter all 6 digits of the verification OTP.');
      return;
    }

    setVerifyingOtp(true);
    try {
      const res = await api.post('auth/verify-email/', {
        email: form.email,
        otp: finalOtp,
      });

      localStorage.setItem('access', res.data.access);
      localStorage.setItem('refresh', res.data.refresh);
      toast.success('Email verified successfully! Welcome to FoodZo!');

      const userRole = res.data.role;
      if (userRole === 'RIDER' || userRole === 'DELIVERY') {
        navigate('/delivery');
      } else if (userRole === 'RESTAURANT_OWNER') {
        navigate('/owner');
      } else {
        navigate('/');
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Invalid or expired OTP. Please try again.');
    } finally {
      setVerifyingOtp(false);
    }
  };

  const handleResendOtp = async () => {
    if (cooldown > 0) return;
    try {
      const res = await api.post('auth/resend-otp/', { email: form.email });
      if (res.data?.dev_otp) {
        toast.success(`[DEV MODE] OTP: ${res.data.dev_otp}`, { duration: 8000 });
        setOtpValue(res.data.dev_otp);
      } else {
        toast.success('A new verification code has been sent to your email.');
      }
      setCooldown(60);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not resend OTP. Please wait.');
    }
  };

  return (
    <div style={{ maxWidth: 540, margin: '2rem auto', padding: '0 1rem' }}>
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-md)',
          padding: '2.25rem',
        }}
      >
        {step === 'REGISTER' ? (
          <>
            <div style={{ textAlign: 'center', marginBottom: '1.75rem' }}>
              <h1 style={{ fontSize: '1.75rem', color: 'var(--ink)', marginBottom: '0.35rem', fontWeight: 800 }}>
                Create your Account
              </h1>
              <p style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
                Join {APP_NAME} to order fresh meals, partner as a kitchen, or deliver
              </p>
            </div>

            {/* Role Selector Tabs */}
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(3, 1fr)',
                gap: '8px',
                marginBottom: '1.5rem',
                background: 'var(--bg)',
                padding: '4px',
                borderRadius: 'var(--radius-md)',
              }}
            >
              {[
                { id: 'CUSTOMER', label: 'Customer', icon: ShoppingBag },
                { id: 'RIDER', label: 'Rider Partner', icon: Bike },
                { id: 'RESTAURANT_OWNER', label: 'Restaurant', icon: Store },
              ].map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setForm({ ...form, role: id })}
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    gap: '4px',
                    padding: '8px 4px',
                    borderRadius: 'var(--radius-sm)',
                    border: 'none',
                    background: form.role === id ? 'var(--surface)' : 'transparent',
                    color: form.role === id ? 'var(--primary)' : 'var(--muted)',
                    fontWeight: form.role === id ? 700 : 500,
                    fontSize: '0.8rem',
                    cursor: 'pointer',
                    boxShadow: form.role === id ? 'var(--shadow-xs)' : 'none',
                    transition: 'all 0.15s ease',
                  }}
                >
                  <Icon size={18} />
                  {label}
                </button>
              ))}
            </div>

            <form onSubmit={handleRegisterSubmit} noValidate>
              {/* Honeypot field (hidden from human users) */}
              <div style={{ display: 'none' }} aria-hidden="true">
                <input
                  type="text"
                  name="honeypot"
                  tabIndex="-1"
                  value={form.honeypot}
                  onChange={(e) => setForm({ ...form, honeypot: e.target.value })}
                  autoComplete="off"
                />
              </div>

              {/* Full Name */}
              <div style={{ marginBottom: '1.1rem' }}>
                <label style={{ display: 'block', fontSize: '0.82rem', fontWeight: 700, marginBottom: '4px' }}>
                  Full Name
                </label>
                <div style={{ position: 'relative' }}>
                  <User size={16} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--muted)' }} />
                  <input
                    type="text"
                    name="full_name"
                    required
                    placeholder="e.g. Aarav Sharma"
                    value={form.full_name}
                    aria-invalid={Boolean(errors.full_name)}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    style={{
                      width: '100%',
                      padding: '9px 12px 9px 38px',
                      borderRadius: 'var(--radius-md)',
                      border: errors.full_name ? '1.5px solid var(--danger)' : '1px solid var(--border)',
                      background: 'var(--bg)',
                      color: 'var(--ink)',
                      fontSize: '0.9rem',
                    }}
                  />
                </div>
                {errors.full_name && <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>{errors.full_name}</span>}
              </div>

              {/* Username with Live Availability Indicator */}
              <div style={{ marginBottom: '1.1rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700 }}>Username</label>
                  {availChecking.username && <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Checking...</span>}
                  {availStatus.username === 'AVAILABLE' && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--success)', fontWeight: 700 }}>✓ Available</span>
                  )}
                  {availStatus.username && availStatus.username !== 'AVAILABLE' && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--danger)', fontWeight: 600 }}>{availStatus.username}</span>
                  )}
                </div>
                <div style={{ position: 'relative' }}>
                  <input
                    type="text"
                    name="username"
                    required
                    placeholder="e.g. aarav_01"
                    value={form.username}
                    aria-invalid={Boolean(errors.username)}
                    onChange={(e) => setForm({ ...form, username: e.target.value.toLowerCase().replace(/\s/g, '') })}
                    style={{
                      width: '100%',
                      padding: '9px 12px',
                      borderRadius: 'var(--radius-md)',
                      border: errors.username ? '1.5px solid var(--danger)' : '1px solid var(--border)',
                      background: 'var(--bg)',
                      color: 'var(--ink)',
                      fontSize: '0.9rem',
                    }}
                  />
                </div>
                {errors.username && <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>{errors.username}</span>}
              </div>

              {/* Email with Availability Check */}
              <div style={{ marginBottom: '1.1rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700 }}>Email Address</label>
                  {availChecking.email && <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Checking...</span>}
                  {availStatus.email === 'AVAILABLE' && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--success)', fontWeight: 700 }}>✓ Valid</span>
                  )}
                  {availStatus.email && availStatus.email !== 'AVAILABLE' && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--danger)', fontWeight: 600 }}>{availStatus.email}</span>
                  )}
                </div>
                <div style={{ position: 'relative' }}>
                  <Mail size={16} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--muted)' }} />
                  <input
                    type="email"
                    name="email"
                    required
                    placeholder="e.g. aarav@example.com"
                    value={form.email}
                    aria-invalid={Boolean(errors.email)}
                    onChange={(e) => setForm({ ...form, email: e.target.value.toLowerCase() })}
                    style={{
                      width: '100%',
                      padding: '9px 12px 9px 38px',
                      borderRadius: 'var(--radius-md)',
                      border: errors.email ? '1.5px solid var(--danger)' : '1px solid var(--border)',
                      background: 'var(--bg)',
                      color: 'var(--ink)',
                      fontSize: '0.9rem',
                    }}
                  />
                </div>
                {errors.email && <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>{errors.email}</span>}
              </div>

              {/* Phone Number (+91) with Availability Check */}
              <div style={{ marginBottom: '1.1rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700 }}>Mobile Phone (+91)</label>
                  {availChecking.phone && <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Checking...</span>}
                  {availStatus.phone === 'AVAILABLE' && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--success)', fontWeight: 700 }}>✓ Valid</span>
                  )}
                  {availStatus.phone && availStatus.phone !== 'AVAILABLE' && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--danger)', fontWeight: 600 }}>{availStatus.phone}</span>
                  )}
                </div>
                <div style={{ position: 'relative', display: 'flex' }}>
                  <span
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      padding: '0 10px',
                      background: 'var(--border)',
                      borderRadius: 'var(--radius-md) 0 0 var(--radius-md)',
                      fontSize: '0.85rem',
                      fontWeight: 700,
                      color: 'var(--ink)',
                    }}
                  >
                    +91
                  </span>
                  <input
                    type="tel"
                    name="phone"
                    required
                    maxLength={10}
                    placeholder="9876543210"
                    value={form.phone}
                    aria-invalid={Boolean(errors.phone)}
                    onChange={(e) => setForm({ ...form, phone: e.target.value.replace(/\D/g, '') })}
                    style={{
                      flex: 1,
                      padding: '9px 12px',
                      borderRadius: '0 var(--radius-md) var(--radius-md) 0',
                      border: errors.phone ? '1.5px solid var(--danger)' : '1px solid var(--border)',
                      background: 'var(--bg)',
                      color: 'var(--ink)',
                      fontSize: '0.9rem',
                    }}
                  />
                </div>
                {errors.phone && <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>{errors.phone}</span>}
              </div>

              {/* Password with Strength Indicator */}
              <div style={{ marginBottom: '1.1rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700 }}>Password</label>
                  {form.password && (
                    <span style={{ fontSize: '0.72rem', color: pwStrength.color, fontWeight: 700 }}>
                      Strength: {pwStrength.label}
                    </span>
                  )}
                </div>
                <div style={{ position: 'relative' }}>
                  <Lock size={16} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--muted)' }} />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    name="password"
                    required
                    placeholder="Min 8 chars, 1 uppercase, digit & symbol"
                    value={form.password}
                    aria-invalid={Boolean(errors.password)}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    style={{
                      width: '100%',
                      padding: '9px 40px 9px 38px',
                      borderRadius: 'var(--radius-md)',
                      border: errors.password ? '1.5px solid var(--danger)' : '1px solid var(--border)',
                      background: 'var(--bg)',
                      color: 'var(--ink)',
                      fontSize: '0.9rem',
                    }}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    style={{
                      position: 'absolute',
                      right: 12,
                      top: 10,
                      background: 'none',
                      border: 'none',
                      color: 'var(--muted)',
                      cursor: 'pointer',
                    }}
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
                {/* Strength Meter Bar */}
                {form.password && (
                  <div style={{ height: 4, width: '100%', background: 'var(--border)', borderRadius: 2, marginTop: 6, overflow: 'hidden' }}>
                    <div
                      style={{
                        height: '100%',
                        width: `${(pwStrength.score / 3) * 100}%`,
                        backgroundColor: pwStrength.color,
                        transition: 'width 0.25s ease',
                      }}
                    />
                  </div>
                )}
                {errors.password && <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>{errors.password}</span>}
              </div>

              {/* Confirm Password */}
              <div style={{ marginBottom: '1.25rem' }}>
                <label style={{ display: 'block', fontSize: '0.82rem', fontWeight: 700, marginBottom: '4px' }}>
                  Confirm Password
                </label>
                <div style={{ position: 'relative' }}>
                  <input
                    type={showPassword ? 'text' : 'password'}
                    name="confirm_password"
                    required
                    placeholder="Re-enter password"
                    value={form.confirm_password}
                    aria-invalid={Boolean(errors.confirm_password)}
                    onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                    style={{
                      width: '100%',
                      padding: '9px 12px',
                      borderRadius: 'var(--radius-md)',
                      border: errors.confirm_password ? '1.5px solid var(--danger)' : '1px solid var(--border)',
                      background: 'var(--bg)',
                      color: 'var(--ink)',
                      fontSize: '0.9rem',
                    }}
                  />
                </div>
                {errors.confirm_password && (
                  <span style={{ fontSize: '0.75rem', color: 'var(--danger)' }}>{errors.confirm_password}</span>
                )}
              </div>

              {/* Rider Specific Fields */}
              {form.role === 'RIDER' && (
                <div
                  style={{
                    background: 'rgba(255,107,53,0.06)',
                    padding: '1rem',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid rgba(255,107,53,0.2)',
                    marginBottom: '1.25rem',
                  }}
                >
                  <div style={{ fontWeight: 700, fontSize: '0.85rem', marginBottom: '8px', color: 'var(--primary)' }}>
                    Rider Onboarding Details
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', marginBottom: '8px' }}>
                    <div>
                      <label style={{ fontSize: '0.75rem', fontWeight: 700 }}>Vehicle Type</label>
                      <select
                        value={form.vehicle_type}
                        onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })}
                        style={{ width: '100%', padding: '7px', borderRadius: 6, border: '1px solid var(--border)' }}
                      >
                        <option value="Bike">Motorcycle / Bike</option>
                        <option value="Scooter">Scooter / Moped</option>
                        <option value="EV_Bike">Electric Bike</option>
                      </select>
                    </div>
                    <div>
                      <label style={{ fontSize: '0.75rem', fontWeight: 700 }}>Vehicle Number</label>
                      <input
                        type="text"
                        placeholder="TN09AB1234"
                        value={form.vehicle_number}
                        onChange={(e) => setForm({ ...form, vehicle_number: e.target.value.toUpperCase() })}
                        style={{ width: '100%', padding: '7px', borderRadius: 6, border: '1px solid var(--border)' }}
                      />
                    </div>
                  </div>
                  <div>
                    <label style={{ fontSize: '0.75rem', fontWeight: 700 }}>Emergency Contact Phone</label>
                    <input
                      type="tel"
                      placeholder="Family or Guardian Mobile (+91)"
                      value={form.emergency_contact}
                      onChange={(e) => setForm({ ...form, emergency_contact: e.target.value })}
                      style={{ width: '100%', padding: '7px', borderRadius: 6, border: '1px solid var(--border)' }}
                    />
                  </div>
                </div>
              )}

              {/* Restaurant Owner Specific Fields */}
              {form.role === 'RESTAURANT_OWNER' && (
                <div
                  style={{
                    background: 'rgba(11,42,91,0.05)',
                    padding: '1rem',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid rgba(11,42,91,0.2)',
                    marginBottom: '1.25rem',
                  }}
                >
                  <div style={{ fontWeight: 700, fontSize: '0.85rem', marginBottom: '8px', color: '#0B2A5B' }}>
                    Restaurant Registration Details
                  </div>
                  <div style={{ marginBottom: '8px' }}>
                    <label style={{ fontSize: '0.75rem', fontWeight: 700 }}>Restaurant Name</label>
                    <input
                      type="text"
                      placeholder="e.g. Spice Garden"
                      value={form.restaurant_name}
                      onChange={(e) => setForm({ ...form, restaurant_name: e.target.value })}
                      style={{ width: '100%', padding: '7px', borderRadius: 6, border: '1px solid var(--border)' }}
                    />
                  </div>
                  <div style={{ marginBottom: '8px' }}>
                    <label style={{ fontSize: '0.75rem', fontWeight: 700 }}>Kitchen Address</label>
                    <textarea
                      rows={2}
                      placeholder="Complete physical address with PIN code"
                      value={form.restaurant_address}
                      onChange={(e) => setForm({ ...form, restaurant_address: e.target.value })}
                      style={{ width: '100%', padding: '7px', borderRadius: 6, border: '1px solid var(--border)' }}
                    />
                  </div>
                  <div>
                    <label style={{ fontSize: '0.75rem', fontWeight: 700 }}>FSSAI 14-Digit License</label>
                    <input
                      type="text"
                      maxLength={14}
                      placeholder="14-digit registration number"
                      value={form.fssai_number}
                      onChange={(e) => setForm({ ...form, fssai_number: e.target.value.replace(/\D/g, '') })}
                      style={{ width: '100%', padding: '7px', borderRadius: 6, border: '1px solid var(--border)' }}
                    />
                  </div>
                </div>
              )}

              <Button
                type="submit"
                variant="primary"
                loading={loading}
                style={{ width: '100%', padding: '12px', fontSize: '0.95rem', fontWeight: 700 }}
              >
                Register & Verify Email
              </Button>
            </form>
          </>
        ) : (
          /* STEP 2: EMAIL OTP VERIFICATION */
          <div style={{ textAlign: 'center' }}>
            <div
              style={{
                width: 56,
                height: 56,
                borderRadius: '50%',
                background: 'rgba(255,107,53,0.12)',
                color: 'var(--primary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                margin: '0 auto 1rem',
              }}
            >
              <Mail size={28} />
            </div>

            <h2 style={{ fontSize: '1.5rem', fontWeight: 800, marginBottom: '0.35rem' }}>
              Check your inbox
            </h2>
            <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginBottom: '1.5rem' }}>
              We sent a 6-digit verification code to<br />
              <strong style={{ color: 'var(--ink)' }}>{form.email}</strong>
            </p>

            <OtpInput
              length={6}
              value={otpValue}
              onChange={setOtpValue}
              onComplete={handleVerifyOtp}
              disabled={verifyingOtp}
            />

            <Button
              type="button"
              variant="primary"
              loading={verifyingOtp}
              onClick={() => handleVerifyOtp()}
              style={{ width: '100%', marginTop: '1rem', padding: '12px', fontWeight: 700 }}
            >
              Verify Email & Proceed
            </Button>

            <div style={{ marginTop: '1.25rem', fontSize: '0.85rem', color: 'var(--muted)' }}>
              {cooldown > 0 ? (
                <span>Resend OTP in <strong>{cooldown}s</strong></span>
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
                  <RefreshCw size={14} /> Resend Verification Code
                </button>
              )}
            </div>

            <button
              type="button"
              onClick={() => setStep('REGISTER')}
              style={{
                background: 'none',
                border: 'none',
                color: 'var(--muted)',
                fontSize: '0.8rem',
                marginTop: '1.5rem',
                cursor: 'pointer',
              }}
            >
              ← Back to registration form
            </button>
          </div>
        )}

        <div style={{ textAlign: 'center', marginTop: '1.5rem', fontSize: '0.88rem', color: 'var(--muted)' }}>
          Already have an account?{' '}
          <Link to="/login" style={{ color: 'var(--primary)', fontWeight: 700 }}>
            Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
