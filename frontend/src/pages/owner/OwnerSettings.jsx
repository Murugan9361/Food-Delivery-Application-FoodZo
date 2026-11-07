import React, { useState, useEffect } from 'react';
import {
  Store, MapPin, Clock, Save, Image as ImageIcon,
  Calendar, Check, AlertCircle, Upload, Trash2,
  DollarSign, ShieldCheck, Plus, Sparkles, RefreshCw
} from 'lucide-react';
import { Circle } from '@react-google-maps/api';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Input from '../../components/ui/Input';
import CustomMap from '../../components/map/CustomMap';
import AddressPicker from '../../components/AddressPicker';
import { RestaurantPin } from '../../components/map/CustomMarkers';
import api from '../../api';
import toast from 'react-hot-toast';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

const DEFAULT_HOURS = DAYS.map((d) => ({
  day: d,
  is_closed: false,
  open: '09:00',
  close: '22:00',
  has_shift2: false,
  open2: '',
  close2: '',
}));

export default function OwnerSettings({ onUpdateProfile }) {
  const [activeTab, setActiveTab] = useState('profile'); // 'profile' | 'hours' | 'delivery' | 'media'
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [isDirty, setIsDirty] = useState(false);

  // Hours and Holiday Dates
  const [openingHours, setOpeningHours] = useState(DEFAULT_HOURS);
  const [holidayDates, setHolidayDates] = useState([]);
  const [newHoliday, setNewHoliday] = useState('');

  // Media Upload Files
  const [logoFile, setLogoFile] = useState(null);
  const [bannerFile, setBannerFile] = useState(null);
  const [logoPreview, setLogoPreview] = useState(null);
  const [bannerPreview, setBannerPreview] = useState(null);

  useEffect(() => {
    api.get('owner/restaurant/').then((res) => {
      const p = res.data;
      setProfile(p);
      if (p.opening_hours && Array.isArray(p.opening_hours) && p.opening_hours.length > 0) {
        // Merge with defaults
        const merged = DAYS.map((d) => {
          const found = p.opening_hours.find((h) => h.day?.toLowerCase() === d.toLowerCase());
          return found || {
            day: d,
            is_closed: false,
            open: p.opening_time ? p.opening_time.slice(0, 5) : '09:00',
            close: p.closing_time ? p.closing_time.slice(0, 5) : '22:00',
            has_shift2: false,
            open2: '',
            close2: '',
          };
        });
        setOpeningHours(merged);
      }
      if (p.holiday_dates && Array.isArray(p.holiday_dates)) {
        setHolidayDates(p.holiday_dates);
      }
      if (p.logo) setLogoPreview(p.logo);
      if (p.banner) setBannerPreview(p.banner);
    }).catch(() => {
      toast.error('Failed to load store settings');
    }).finally(() => {
      setLoading(false);
    });
  }, []);

  const handleFieldChange = (field, value) => {
    setProfile((prev) => ({ ...prev, [field]: value }));
    setIsDirty(true);
  };

  const handleHourChange = (index, field, value) => {
    setOpeningHours((prev) => {
      const next = [...prev];
      next[index] = { ...next[index], [field]: value };
      return next;
    });
    setIsDirty(true);
  };

  const handleAddHoliday = () => {
    if (!newHoliday) return;
    if (holidayDates.includes(newHoliday)) {
      toast.error('Date already added');
      return;
    }
    setHolidayDates([...holidayDates, newHoliday]);
    setNewHoliday('');
    setIsDirty(true);
  };

  const handleRemoveHoliday = (dt) => {
    setHolidayDates(holidayDates.filter((d) => d !== dt));
    setIsDirty(true);
  };

  const handleFileSelect = (field, e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (file.size > 2 * 1024 * 1024) {
      toast.error('File size exceeds 2 MB. Please choose a smaller image.');
      return;
    }

    const previewUrl = URL.createObjectURL(file);
    if (field === 'logo') {
      setLogoFile(file);
      setLogoPreview(previewUrl);
    } else {
      setBannerFile(file);
      setBannerPreview(previewUrl);
    }
    setIsDirty(true);
  };

  const handleSave = async (e) => {
    if (e) e.preventDefault();
    setSaving(true);

    try {
      // Use FormData to support multipart WebP image conversion and JSON arrays
      const formData = new FormData();
      formData.append('name', profile.name);
      formData.append('cuisine', profile.cuisine || '');
      formData.append('address', profile.address || '');
      formData.append('lat', profile.lat);
      formData.append('lng', profile.lng);
      formData.append('min_order', Number(profile.min_order || 0));
      formData.append('prep_time_min', Number(profile.prep_time_min || 20));
      formData.append('delivery_radius_km', Number(profile.delivery_radius_km || 7));
      formData.append('packaging_charge', Number(profile.packaging_charge || 0));
      formData.append('image_url', profile.image_url || '');
      formData.append('banner_url', profile.banner_url || '');
      formData.append('opening_hours', JSON.stringify(openingHours));
      formData.append('holiday_dates', JSON.stringify(holidayDates));

      if (logoFile) formData.append('logo', logoFile);
      if (bannerFile) formData.append('banner', bannerFile);

      const res = await api.patch('owner/restaurant/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });

      setProfile(res.data);
      setIsDirty(false);
      if (onUpdateProfile) onUpdateProfile(res.data);
      toast.success('Store configuration saved successfully (Images optimized to WebP)!');
    } catch (err) {
      const errDetail = err.response?.data?.detail || err.response?.data?.logo || err.response?.data?.banner || 'Failed to save settings';
      toast.error(String(errDetail));
    } finally {
      setSaving(false);
    }
  };

  if (loading || !profile) {
    return <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>Loading store settings...</div>;
  }

  const mapCenter = {
    lat: Number(profile.lat) || 13.0827,
    lng: Number(profile.lng) || 80.2707,
  };

  const radiusMeters = (Number(profile.delivery_radius_km) || 7) * 1000;

  const markers = [
    {
      id: 'store-pin',
      lat: mapCenter.lat,
      lng: mapCenter.lng,
      component: (
        <RestaurantPin
          restaurant={{
            name: profile.name,
            logo: logoPreview || profile.logo || profile.image_url,
            delivery_time_min: profile.delivery_time_min,
            avg_rating: profile.avg_rating,
          }}
          isSelected={true}
        />
      ),
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Top Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Store Settings & Operations</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Configure merchant profile, 7-day operating schedule, delivery radius, and branding assets.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
          {isDirty && (
            <span style={{ fontSize: '0.8rem', color: 'var(--warning)', fontWeight: 700 }}>
              ● Unsaved changes
            </span>
          )}
          <Button variant="primary" loading={saving} icon={<Save size={16} />} onClick={handleSave}>
            Save All Settings
          </Button>
        </div>
      </div>

      {/* 4 Settings Tabs */}
      <div style={{ display: 'flex', gap: '0.5rem', borderBottom: '1px solid var(--border)', paddingBottom: '0.5rem' }}>
        {[
          { id: 'profile', label: 'Store Profile', icon: Store },
          { id: 'hours', label: 'Opening Hours & Shifts', icon: Clock },
          { id: 'delivery', label: 'Delivery Radius & Location', icon: MapPin },
          { id: 'media', label: 'Brand & Media Assets', icon: ImageIcon },
        ].map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                padding: '0.55rem 1rem',
                borderRadius: 'var(--radius-md)',
                border: 'none',
                backgroundColor: active ? 'rgba(255, 107, 53, 0.1)' : 'transparent',
                color: active ? 'var(--primary)' : 'var(--muted)',
                fontWeight: active ? 700 : 500,
                fontSize: '0.88rem',
                cursor: 'pointer',
              }}
            >
              <Icon size={16} />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* Main Form Content with Customer Preview Sidebar */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) 300px', gap: '1.5rem', alignItems: 'start' }}>
        <div>
          {/* TAB 1: STORE PROFILE */}
          {activeTab === 'profile' && (
            <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                <div>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                    Restaurant Name *
                  </label>
                  <Input
                    value={profile.name}
                    onChange={(e) => handleFieldChange('name', e.target.value)}
                    required
                  />
                </div>

                <div>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                    Cuisines Tagline
                  </label>
                  <Input
                    value={profile.cuisine}
                    onChange={(e) => handleFieldChange('cuisine', e.target.value)}
                    placeholder="e.g. South Indian, Biryani, Chettinad"
                  />
                </div>
              </div>

              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                  Street Address
                </label>
                <Input
                  value={profile.address}
                  onChange={(e) => handleFieldChange('address', e.target.value)}
                  placeholder="Complete door no, street name, city, pin code"
                />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem' }}>
                <div>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                    Min Order Basket (₹)
                  </label>
                  <Input
                    type="number"
                    value={profile.min_order}
                    onChange={(e) => handleFieldChange('min_order', e.target.value)}
                  />
                </div>

                <div>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                    Packaging Charge (₹)
                  </label>
                  <Input
                    type="number"
                    value={profile.packaging_charge || 0}
                    onChange={(e) => handleFieldChange('packaging_charge', e.target.value)}
                  />
                </div>

                <div>
                  <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                    Kitchen Prep Time (Mins)
                  </label>
                  <Input
                    type="number"
                    value={profile.prep_time_min}
                    onChange={(e) => handleFieldChange('prep_time_min', e.target.value)}
                  />
                </div>
              </div>
            </Card>
          )}

          {/* TAB 2: HOURS & SHIFTS */}
          {activeTab === 'hours' && (
            <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>7-Day Operating Hours</h3>
                <p style={{ color: 'var(--muted)', fontSize: '0.8rem', margin: '0.2rem 0 0' }}>
                  Configure weekly operating schedule. Diners can only place orders when your store is open.
                </p>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                {openingHours.map((sched, idx) => (
                  <div
                    key={sched.day}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.65rem 0.85rem',
                      backgroundColor: sched.is_closed ? 'rgba(229, 72, 77, 0.05)' : 'var(--bg)',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border)',
                      flexWrap: 'wrap',
                      gap: '0.75rem',
                    }}
                  >
                    <div style={{ width: 100, fontWeight: 700, fontSize: '0.88rem' }}>
                      {sched.day}
                    </div>

                    <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.8rem', cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={sched.is_closed}
                        onChange={(e) => handleHourChange(idx, 'is_closed', e.target.checked)}
                      />
                      <span>Closed</span>
                    </label>

                    {!sched.is_closed ? (
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Shift 1:</span>
                        <input
                          type="time"
                          value={sched.open || '09:00'}
                          onChange={(e) => handleHourChange(idx, 'open', e.target.value)}
                          style={{ padding: '0.3rem 0.5rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.82rem' }}
                        />
                        <span>to</span>
                        <input
                          type="time"
                          value={sched.close || '22:00'}
                          onChange={(e) => handleHourChange(idx, 'close', e.target.value)}
                          style={{ padding: '0.3rem 0.5rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.82rem' }}
                        />

                        {/* Optional 2nd Shift */}
                        <label style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontSize: '0.75rem', color: 'var(--primary)', cursor: 'pointer', marginLeft: '0.5rem' }}>
                          <input
                            type="checkbox"
                            checked={sched.has_shift2}
                            onChange={(e) => handleHourChange(idx, 'has_shift2', e.target.checked)}
                          />
                          <span>2nd Shift</span>
                        </label>

                        {sched.has_shift2 && (
                          <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                            <input
                              type="time"
                              value={sched.open2 || ''}
                              onChange={(e) => handleHourChange(idx, 'open2', e.target.value)}
                              style={{ padding: '0.3rem 0.5rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.82rem' }}
                            />
                            <span>to</span>
                            <input
                              type="time"
                              value={sched.close2 || ''}
                              onChange={(e) => handleHourChange(idx, 'close2', e.target.value)}
                              style={{ padding: '0.3rem 0.5rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.82rem' }}
                            />
                          </div>
                        )}
                      </div>
                    ) : (
                      <div style={{ fontSize: '0.8rem', color: 'var(--danger)', fontWeight: 600 }}>
                        Store Closed all day
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* Holiday Dates Picker */}
              <div style={{ marginTop: '1rem', borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
                <h4 style={{ fontSize: '0.9rem', fontWeight: 700, margin: '0 0 0.5rem' }}>Holiday & Closure Dates</h4>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.75rem' }}>
                  <input
                    type="date"
                    value={newHoliday}
                    onChange={(e) => setNewHoliday(e.target.value)}
                    style={{ padding: '0.45rem 0.65rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', fontSize: '0.85rem' }}
                  />
                  <Button variant="outline" size="sm" icon={<Plus size={14} />} onClick={handleAddHoliday}>
                    Add Holiday
                  </Button>
                </div>

                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  {holidayDates.map((dt) => (
                    <span
                      key={dt}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.4rem',
                        backgroundColor: 'rgba(229, 72, 77, 0.08)',
                        color: 'var(--danger)',
                        border: '1px solid rgba(229, 72, 77, 0.2)',
                        padding: '0.3rem 0.6rem',
                        borderRadius: 999,
                        fontSize: '0.78rem',
                        fontWeight: 600,
                      }}
                    >
                      <span>{dt}</span>
                      <button
                        type="button"
                        onClick={() => handleRemoveHoliday(dt)}
                        style={{ background: 'none', border: 'none', color: 'var(--danger)', cursor: 'pointer', padding: 0 }}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
            </Card>
          )}

          {/* TAB 3: DELIVERY RADIUS & PIN */}
          {activeTab === 'delivery' && (
            <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>Delivery Service Radius</h3>
                  <p style={{ color: 'var(--muted)', fontSize: '0.8rem', margin: '0.2rem 0 0' }}>
                    Orders beyond this distance will be automatically rejected.
                  </p>
                </div>

                <div style={{ fontWeight: 800, fontSize: '1.25rem', color: 'var(--primary)' }}>
                  {profile.delivery_radius_km || 7} km
                </div>
              </div>

              <input
                type="range"
                min="1"
                max="25"
                step="0.5"
                value={profile.delivery_radius_km || 7}
                onChange={(e) => handleFieldChange('delivery_radius_km', e.target.value)}
                style={{ width: '100%', accentColor: 'var(--primary)', cursor: 'pointer' }}
              />

              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                  Set Store GPS Pin & Address Search:
                </label>
                <AddressPicker
                  initialAddress={profile.address}
                  initialPos={{ lat: Number(profile.lat) || 13.0827, lng: Number(profile.lng) || 80.2707 }}
                  onSelect={({ address, lat, lng }) => {
                    setProfile((prev) => ({ ...prev, address, lat, lng }));
                    setIsDirty(true);
                  }}
                />
              </div>

              {/* Map with interactive circle */}
              <div style={{ height: 320, borderRadius: 'var(--radius-md)', overflow: 'hidden' }}>
                <CustomMap
                  center={mapCenter}
                  zoom={12}
                  markers={markers}
                  height="100%"
                  interactive={true}
                >
                  <Circle
                    center={mapCenter}
                    radius={radiusMeters}
                    options={{
                      strokeColor: '#FF6B35',
                      strokeOpacity: 0.8,
                      strokeWeight: 2,
                      fillColor: '#FF6B35',
                      fillOpacity: 0.15,
                    }}
                  />
                </CustomMap>
              </div>
            </Card>
          )}

          {/* TAB 4: BRAND & MEDIA ASSETS */}
          {activeTab === 'media' && (
            <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
              <div>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>Branding Images & Banners</h3>
                <p style={{ color: 'var(--muted)', fontSize: '0.8rem', margin: '0.2rem 0 0' }}>
                  Provide direct HTTP/HTTPS image URLs or upload brand assets (URL is preferred and works across all devices).
                </p>
              </div>

              {/* Image URL Input */}
              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.4rem' }}>
                  Restaurant Logo / Avatar Image URL (HTTP/HTTPS only)
                </label>
                <Input
                  placeholder="https://images.unsplash.com/..."
                  value={profile.image_url || ''}
                  onChange={(e) => {
                    setProfile({ ...profile, image_url: e.target.value });
                    setIsDirty(true);
                  }}
                />
              </div>

              {/* Banner URL Input */}
              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.4rem' }}>
                  Store Banner Cover URL (HTTP/HTTPS only)
                </label>
                <Input
                  placeholder="https://images.unsplash.com/..."
                  value={profile.banner_url || ''}
                  onChange={(e) => {
                    setProfile({ ...profile, banner_url: e.target.value });
                    setIsDirty(true);
                  }}
                />
              </div>

              {/* Logo Upload */}
              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.4rem' }}>
                  Restaurant Logo / Avatar
                </label>
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                  <div
                    style={{
                      width: 80,
                      height: 80,
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'var(--bg)',
                      border: '1px solid var(--border)',
                      overflow: 'hidden',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    {logoPreview ? (
                      <img src={logoPreview} alt="Logo" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                    ) : (
                      <Store size={30} color="var(--muted)" />
                    )}
                  </div>
                  <div>
                    <input
                      type="file"
                      accept="image/*"
                      id="logo-upload"
                      onChange={(e) => handleFileSelect('logo', e)}
                      style={{ display: 'none' }}
                    />
                    <label htmlFor="logo-upload">
                      <Button variant="outline" size="sm" as="span" icon={<Upload size={14} />} style={{ cursor: 'pointer' }}>
                        Upload Logo (WebP)
                      </Button>
                    </label>
                    <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: '0.35rem' }}>
                      Recommended: 400x400 square image, max 2MB.
                    </div>
                  </div>
                </div>
              </div>

              {/* Banner Upload */}
              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.4rem' }}>
                  Store Banner / Cover Photo
                </label>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                  <div
                    style={{
                      width: '100%',
                      height: 140,
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: 'var(--bg)',
                      border: '1px solid var(--border)',
                      overflow: 'hidden',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    {bannerPreview ? (
                      <img src={bannerPreview} alt="Banner" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                    ) : (
                      <ImageIcon size={36} color="var(--muted)" />
                    )}
                  </div>
                  <div>
                    <input
                      type="file"
                      accept="image/*"
                      id="banner-upload"
                      onChange={(e) => handleFileSelect('banner', e)}
                      style={{ display: 'none' }}
                    />
                    <label htmlFor="banner-upload">
                      <Button variant="outline" size="sm" as="span" icon={<Upload size={14} />} style={{ cursor: 'pointer' }}>
                        Upload Banner (WebP)
                      </Button>
                    </label>
                    <div style={{ fontSize: '0.72rem', color: 'var(--muted)', marginTop: '0.35rem' }}>
                      Recommended: 1200x500 landscape cover photo, max 2MB.
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          )}
        </div>

        {/* SIDEBAR: LIVE CUSTOMER PREVIEW CARD */}
        <div style={{ position: 'sticky', top: 80, display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--muted)', textTransform: 'uppercase' }}>
            Live Diner Card Preview:
          </div>

          <Card style={{ overflow: 'hidden', padding: 0, boxShadow: 'var(--shadow-md)' }}>
            <div style={{ height: 120, position: 'relative', backgroundColor: '#e5e7eb' }}>
              <img
                src={bannerPreview || profile.banner_url || 'https://images.unsplash.com/photo-1555396273-367ea4eb4db5?w=600'}
                alt="Store Banner"
                style={{ width: '100%', height: '100%', objectFit: 'cover' }}
              />
              <div
                style={{
                  position: 'absolute',
                  top: 10,
                  right: 10,
                  backgroundColor: profile.is_currently_open ? 'var(--success)' : 'var(--danger)',
                  color: '#fff',
                  fontSize: '0.68rem',
                  fontWeight: 800,
                  padding: '0.2rem 0.5rem',
                  borderRadius: 999,
                }}
              >
                {profile.is_currently_open ? 'OPEN NOW' : 'CLOSED'}
              </div>
            </div>

            <div style={{ padding: '0.85rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 800 }}>{profile.name || 'Store Name'}</h4>
                <div style={{ backgroundColor: 'rgba(245, 179, 1, 0.15)', color: 'var(--star)', fontSize: '0.75rem', fontWeight: 800, padding: '0.15rem 0.4rem', borderRadius: 'var(--radius-sm)' }}>
                  ★ {Number(profile.avg_rating || 4.5).toFixed(1)}
                </div>
              </div>

              <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.2rem', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {profile.cuisine || 'Multi-Cuisine'}
              </div>

              <div style={{ borderTop: '1px dashed var(--border)', marginTop: '0.6rem', paddingTop: '0.6rem', display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--ink)' }}>
                <span>Prep: <strong>{profile.prep_time_min || 20}m</strong></span>
                <span>Min: <strong>₹{profile.min_order || 0}</strong></span>
                <span>Pack: <strong>₹{profile.packaging_charge || 0}</strong></span>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
