import React, { useState, useEffect } from 'react';
import { Settings as SettingsIcon, Save, RefreshCw, DollarSign, Percent, ShieldCheck } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Input from '../../components/ui/Input';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Settings() {
  const [settings, setSettings] = useState({
    commission_percent: 15,
    base_delivery_fee: 30,
    per_km_fee: 10,
    platform_fee: 5,
    free_delivery_threshold: 499,
    offer_expiry_seconds: 30,
    default_dispatch_radius_km: 5,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [reason, setReason] = useState('');

  const fetchSettings = async () => {
    try {
      setLoading(true);
      const res = await api.get('superadmin/settings/');
      if (res.data) {
        setSettings((prev) => ({ ...prev, ...res.data }));
      }
    } catch {
      toast.error('Failed to load platform settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    if (!reason.trim()) {
      toast.error('A non-empty reason is required for administrative settings changes.');
      return;
    }
    setSaving(true);
    try {
      await api.patch('superadmin/settings/', {
        ...settings,
        reason: reason.trim(),
      });
      toast.success('Platform configurations saved successfully.');
      setReason('');
      fetchSettings();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update settings.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Platform Fee & Algorithm Settings</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Configure commission tiers, customer delivery fee formula, dispatch radii, and wave offer timers.
          </p>
        </div>
        <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={fetchSettings} disabled={loading}>
          Refresh
        </Button>
      </div>

      <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>Financial & Fee Parameters</h3>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Default Restaurant Commission (%)
              </label>
              <Input
                type="number"
                value={settings.commission_percent}
                onChange={(e) => setSettings({ ...settings, commission_percent: Number(e.target.value) })}
              />
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Base Delivery Fee (₹)
              </label>
              <Input
                type="number"
                value={settings.base_delivery_fee}
                onChange={(e) => setSettings({ ...settings, base_delivery_fee: Number(e.target.value) })}
              />
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Per KM Distance Fee (₹)
              </label>
              <Input
                type="number"
                value={settings.per_km_fee}
                onChange={(e) => setSettings({ ...settings, per_km_fee: Number(e.target.value) })}
              />
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Customer Platform Service Fee (₹)
              </label>
              <Input
                type="number"
                value={settings.platform_fee}
                onChange={(e) => setSettings({ ...settings, platform_fee: Number(e.target.value) })}
              />
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Free Delivery Order Threshold (₹)
              </label>
              <Input
                type="number"
                value={settings.free_delivery_threshold}
                onChange={(e) => setSettings({ ...settings, free_delivery_threshold: Number(e.target.value) })}
              />
            </div>
          </div>
        </Card>

        <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <h3 style={{ fontSize: '1rem', fontWeight: 700, margin: 0 }}>Dispatch Algorithm Rules</h3>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem' }}>
            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Rider Offer Expiry Timer (Seconds)
              </label>
              <Input
                type="number"
                value={settings.offer_expiry_seconds}
                onChange={(e) => setSettings({ ...settings, offer_expiry_seconds: Number(e.target.value) })}
              />
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Default Dispatch Radius (KM)
              </label>
              <Input
                type="number"
                value={settings.default_dispatch_radius_km}
                onChange={(e) => setSettings({ ...settings, default_dispatch_radius_km: Number(e.target.value) })}
              />
            </div>
          </div>

          <div style={{ borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
            <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
              Audited Reason for Configuration Change (Mandatory):
            </label>
            <Input
              placeholder="Explain reasons for adjustment of fees or dispatch timers..."
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '0.5rem' }}>
            <Button
              type="submit"
              variant="primary"
              icon={<Save size={14} />}
              disabled={saving || !reason.trim()}
            >
              {saving ? 'Saving...' : 'Save Configurations'}
            </Button>
          </div>
        </Card>
      </form>
    </div>
  );
}
