import React, { useState, useEffect } from 'react';
import { Store, MapPin, Clock, Save, Image as ImageIcon } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Input from '../../components/ui/Input';
import CustomMap from '../../components/map/CustomMap';
import AddressPicker from '../../components/AddressPicker';
import { RestaurantPin } from '../../components/map/CustomMarkers';
import api from '../../api';
import toast from 'react-hot-toast';

export default function OwnerSettings({ onUpdateProfile }) {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get('owner/restaurant/').then((res) => {
      setProfile(res.data);
    }).catch(() => {
      toast.error('Failed to load store settings');
    }).finally(() => {
      setLoading(false);
    });
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.patch('owner/restaurant/', {
        name: profile.name,
        cuisine: profile.cuisine,
        address: profile.address,
        lat: profile.lat,
        lng: profile.lng,
        min_order: Number(profile.min_order),
        prep_time_min: Number(profile.prep_time_min),
        delivery_radius_km: Number(profile.delivery_radius_km),
        image_url: profile.image_url,
        banner_url: profile.banner_url,
        opening_time: profile.opening_time || null,
        closing_time: profile.closing_time || null,
      });
      setProfile(res.data);
      if (onUpdateProfile) onUpdateProfile(res.data);
      toast.success('Store profile updated successfully!');
    } catch {
      toast.error('Failed to save settings');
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

  const markers = [
    {
      id: 'store-pin',
      lat: mapCenter.lat,
      lng: mapCenter.lng,
      component: (
        <RestaurantPin
          restaurant={{
            name: profile.name,
            logo: profile.logo || profile.image_url,
            delivery_time_min: profile.delivery_time_min,
            avg_rating: profile.avg_rating,
          }}
          isSelected={true}
        />
      ),
    },
  ];

  return (
    <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem', maxWidth: 860 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Store Configuration</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Update restaurant profile, operating hours, and dispatch delivery radius.
          </p>
        </div>

        <Button variant="primary" type="submit" loading={saving} icon={<Save size={16} />}>
          Save Changes
        </Button>
      </div>

      {/* Basic Info */}
      <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <h3 style={{ fontSize: '1.05rem', fontWeight: 700, margin: 0 }}>Store Profile</h3>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Restaurant Name
            </label>
            <Input
              value={profile.name}
              onChange={(e) => setProfile({ ...profile, name: e.target.value })}
              required
            />
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Cuisines Tagline
            </label>
            <Input
              value={profile.cuisine}
              onChange={(e) => setProfile({ ...profile, cuisine: e.target.value })}
              placeholder="e.g. South Indian, Biryani, Chettinad"
            />
          </div>
        </div>

        <div>
          <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.4rem' }}>
            Store Location & Address
          </label>
          <AddressPicker
            initialAddress={profile.address}
            initialPos={{ lat: Number(profile.lat) || 13.0827, lng: Number(profile.lng) || 80.2707 }}
            onSelect={({ address, lat, lng }) => {
              setProfile((prev) => ({
                ...prev,
                address,
                lat,
                lng,
              }));
            }}
          />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Logo / Avatar URL
            </label>
            <Input
              value={profile.image_url || ''}
              onChange={(e) => setProfile({ ...profile, image_url: e.target.value })}
              placeholder="https://..."
            />
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Banner Image URL
            </label>
            <Input
              value={profile.banner_url || ''}
              onChange={(e) => setProfile({ ...profile, banner_url: e.target.value })}
              placeholder="https://..."
            />
          </div>
        </div>
      </Card>

      {/* Operating Timing & Prep */}
      <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <h3 style={{ fontSize: '1.05rem', fontWeight: 700, margin: 0 }}>Kitchen & Service Rules</h3>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Average Prep Time (Min)
            </label>
            <Input
              type="number"
              value={profile.prep_time_min}
              onChange={(e) => setProfile({ ...profile, prep_time_min: e.target.value })}
            />
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Min Order Basket (₹)
            </label>
            <Input
              type="number"
              value={profile.min_order}
              onChange={(e) => setProfile({ ...profile, min_order: e.target.value })}
            />
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Platform Commission
            </label>
            <div style={{ padding: '0.65rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)', fontWeight: 700, fontSize: '0.9rem', color: 'var(--muted)' }}>
              {profile.commission_percent || 15}% per order
            </div>
          </div>
        </div>
      </Card>

      {/* Delivery Radius Map */}
      <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <h3 style={{ fontSize: '1.05rem', fontWeight: 700, margin: 0 }}>Delivery Service Radius</h3>
            <p style={{ color: 'var(--muted)', fontSize: '0.82rem', margin: '0.2rem 0 0' }}>
              Only customers located within this radius can order from your kitchen.
            </p>
          </div>

          <div style={{ fontWeight: 800, fontSize: '1.2rem', color: 'var(--primary)' }}>
            {profile.delivery_radius_km || 7} km
          </div>
        </div>

        <input
          type="range"
          min="1"
          max="20"
          step="0.5"
          value={profile.delivery_radius_km || 7}
          onChange={(e) => setProfile({ ...profile, delivery_radius_km: e.target.value })}
          style={{ width: '100%', accentColor: 'var(--primary)', cursor: 'pointer' }}
        />

        <div style={{ height: 260, borderRadius: 'var(--radius-md)', overflow: 'hidden' }}>
          <CustomMap
            center={mapCenter}
            zoom={12}
            markers={markers}
            height="100%"
            interactive={false}
          />
        </div>
      </Card>
    </form>
  );
}
