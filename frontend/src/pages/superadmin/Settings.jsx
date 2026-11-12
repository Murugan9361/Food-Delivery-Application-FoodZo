import React, { useState, useEffect } from 'react';
import {
  Settings as SettingsIcon, Save, RefreshCw, DollarSign, Percent,
  ShieldCheck, Smartphone, Send, AlertTriangle, CheckCircle2,
  FileText, RotateCcw, Lock, Mail
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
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

  // SMS Gateway & Templates State
  const [smsStatus, setSmsStatus] = useState(null);
  const [smsLoading, setSmsLoading] = useState(false);
  const [testModalOpen, setTestModalOpen] = useState(false);
  const [testPhone, setTestPhone] = useState('');
  const [testMessage, setTestMessage] = useState('This is a test notification from FoodZo super admin central.');
  const [sendingTest, setSendingTest] = useState(false);

  // Email Gateway State
  const [emailStatus, setEmailStatus] = useState(null);
  const [emailLoading, setEmailLoading] = useState(false);
  const [testEmailModalOpen, setTestEmailModalOpen] = useState(false);
  const [testEmailAddress, setTestEmailAddress] = useState('');
  const [sendingTestEmail, setSendingTestEmail] = useState(false);

  // Template Editor State
  const [templatesModalOpen, setTemplatesModalOpen] = useState(false);
  const [templatesList, setTemplatesList] = useState([]);
  const [selectedTemplateEvent, setSelectedTemplateEvent] = useState(null);
  const [templateBody, setTemplateBody] = useState('');
  const [savingTemplate, setSavingTemplate] = useState(false);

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

  const fetchSmsStatus = async () => {
    try {
      setSmsLoading(true);
      const res = await api.get('superadmin/sms/status/');
      setSmsStatus(res.data);
    } catch {
      // Non-blocking in dev
    } finally {
      setSmsLoading(false);
    }
  };

  const fetchTemplates = async () => {
    try {
      const res = await api.get('superadmin/sms/templates/');
      const items = Array.isArray(res.data) ? res.data : [];
      setTemplatesList(items);
      if (items.length > 0 && !selectedTemplateEvent) {
        setSelectedTemplateEvent(items[0].event);
        setTemplateBody(items[0].body);
      }
    } catch {
      toast.error('Failed to load SMS templates.');
    }
  };

  const fetchEmailStatus = async () => {
    try {
      setEmailLoading(true);
      const res = await api.get('superadmin/email/status/');
      setEmailStatus(res.data);
    } catch {
      // Non-blocking in dev
    } finally {
      setEmailLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
    fetchSmsStatus();
    fetchEmailStatus();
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

  const handleSendTestSms = async (e) => {
    e.preventDefault();
    if (!testPhone.trim()) {
      toast.error('Please enter a recipient phone number (e.g. +919876543210)');
      return;
    }
    setSendingTest(true);
    try {
      const res = await api.post('superadmin/sms/send-test/', {
        phone: testPhone.trim(),
        message: testMessage.trim(),
        confirm: true,
      });
      toast.success(res.data.message || 'Test SMS dispatched!');
      setTestModalOpen(false);
      setTestPhone('');
    } catch (err) {
      toast.error(err.response?.data?.detail || err.response?.data?.message || 'Failed to send test SMS');
    } finally {
      setSendingTest(false);
    }
  };

  const handleSendTestEmail = async (e) => {
    e.preventDefault();
    if (!testEmailAddress.trim()) {
      toast.error('Please enter a recipient email address');
      return;
    }
    setSendingTestEmail(true);
    try {
      const res = await api.post('superadmin/email/send-test/', {
        email: testEmailAddress.trim(),
        confirm: true,
      });
      toast.success(res.data.detail || 'Test email dispatched successfully!');
      setTestEmailModalOpen(false);
      setTestEmailAddress('');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to send test email');
    } finally {
      setSendingTestEmail(false);
    }
  };

  const handleSelectTemplate = (tmpl) => {
    setSelectedTemplateEvent(tmpl.event);
    setTemplateBody(tmpl.body);
  };

  const handleSaveTemplate = async () => {
    if (!selectedTemplateEvent || !templateBody.trim()) return;
    setSavingTemplate(true);
    try {
      await api.put(`superadmin/sms/templates/${selectedTemplateEvent}/`, {
        body: templateBody,
      });
      toast.success('SMS template updated successfully!');
      fetchTemplates();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update template');
    } finally {
      setSavingTemplate(false);
    }
  };

  const handleRestoreTemplateDefault = async () => {
    if (!selectedTemplateEvent) return;
    try {
      const res = await api.post(`superadmin/sms/templates/${selectedTemplateEvent}/restore/`);
      toast.success('Restored to default template');
      setTemplateBody(res.data?.body || '');
      fetchTemplates();
    } catch {
      toast.error('Could not restore default template');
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

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Identifier Retention Policy (Days, 0 = immediate release)
              </label>
              <Input
                type="number"
                min="0"
                max="365"
                data-testid="sa-settings-retention-save"
                value={settings.identifier_retention_days ?? 30}
                onChange={(e) => setSettings({ ...settings, identifier_retention_days: Number(e.target.value) })}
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
              data-testid="sa-settings-save"
              aria-label="Save Platform Settings"
              icon={<Save size={14} />}
              disabled={saving || !reason.trim()}
            >
              {saving ? 'Saving...' : 'Save Configurations'}
            </Button>
          </div>
        </Card>
      </form>

      {/* Twilio SMS Notification Gateway Card */}
      <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ width: 36, height: 36, borderRadius: 'var(--radius-md)', backgroundColor: 'rgba(225, 29, 72, 0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Smartphone size={20} color="#E11D48" />
            </div>
            <div>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, margin: 0 }}>Twilio SMS Gateway Integration</h3>
              <p style={{ color: 'var(--muted)', fontSize: '0.82rem', margin: '0.15rem 0 0' }}>
                Multi-channel transactional SMS for order placement, kitchen updates, and delivery verification PINs.
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Button
              variant="outline"
              size="sm"
              icon={<FileText size={14} />}
              onClick={() => {
                fetchTemplates();
                setTemplatesModalOpen(true);
              }}
            >
              SMS Templates
            </Button>
            <Button
              variant="primary"
              size="sm"
              data-testid="sa-settings-send-test-sms"
              aria-label="Send Test SMS"
              icon={<Send size={14} />}
              onClick={() => setTestModalOpen(true)}
            >
              Send Test SMS
            </Button>
          </div>
        </div>

        {/* Status Grid */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', backgroundColor: 'var(--bg)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Backend Engine:</span>
            <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6, marginTop: 2 }}>
              <span style={{ textTransform: 'uppercase', fontSize: '0.88rem' }}>{smsStatus?.backend || 'console'}</span>
              <span
                style={{
                  fontSize: '0.7rem',
                  padding: '2px 6px',
                  borderRadius: 4,
                  fontWeight: 800,
                  backgroundColor: smsStatus?.backend === 'twilio' ? 'rgba(27, 166, 114, 0.15)' : 'rgba(59, 130, 246, 0.15)',
                  color: smsStatus?.backend === 'twilio' ? 'var(--success)' : '#2563EB',
                }}
              >
                {smsStatus?.backend === 'twilio' ? 'LIVE TWILIO' : 'CONSOLE SIMULATOR'}
              </span>
            </div>
          </div>

          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Account SID:</span>
            <div style={{ fontFamily: 'monospace', fontWeight: 700, fontSize: '0.85rem', marginTop: 2 }}>
              {smsStatus?.account_sid_masked || 'AC****************************'}
            </div>
          </div>

          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>From Sender / Number:</span>
            <div style={{ fontFamily: 'monospace', fontWeight: 700, fontSize: '0.85rem', marginTop: 2 }}>
              {smsStatus?.from_number_masked || smsStatus?.messaging_service_sid_masked || 'Twilio Default'}
            </div>
          </div>

          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Status Webhook URL:</span>
            <div style={{ fontFamily: 'monospace', fontSize: '0.75rem', color: 'var(--ink)', wordBreak: 'break-all', marginTop: 2 }}>
              {smsStatus?.callback_url || '/api/webhooks/twilio/status/'}
            </div>
          </div>
        </div>

        {/* Security & Trial Notes */}
        <div style={{ backgroundColor: 'rgba(245, 158, 11, 0.08)', border: '1px solid rgba(245, 158, 11, 0.25)', borderRadius: 'var(--radius-md)', padding: '0.85rem', display: 'flex', alignItems: 'flex-start', gap: 10 }}>
          <AlertTriangle size={18} color="#D97706" style={{ flexShrink: 0, marginTop: 2 }} />
          <div style={{ fontSize: '0.8rem', color: 'var(--ink)', lineHeight: 1.45 }}>
            <strong>Trial Account Notice:</strong> On Twilio trial projects, outbound messages can only reach numbers pre-verified in your Twilio Console (Error 21608). For production, upgrade the Twilio project and register DLT headers for Indian sender compliance.
          </div>
        </div>
      </Card>

      {/* Email SMTP Gateway Configuration Card */}
      <Card style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{ width: 36, height: 36, borderRadius: 'var(--radius-md)', backgroundColor: 'rgba(37, 99, 235, 0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Mail size={20} color="#2563EB" />
            </div>
            <div>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, margin: 0 }}>Email SMTP Gateway Integration</h3>
              <p style={{ color: 'var(--muted)', fontSize: '0.82rem', margin: '0.15rem 0 0' }}>
                Transactional email delivery for customer verification OTPs, order receipts, and admin alerts.
              </p>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Button
              variant="primary"
              size="sm"
              data-testid="sa-settings-send-test-email"
              aria-label="Send Test Email"
              icon={<Send size={14} />}
              onClick={() => setTestEmailModalOpen(true)}
            >
              Send Test Email
            </Button>
          </div>
        </div>

        {/* Email Status Grid */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', backgroundColor: 'var(--bg)', padding: '1rem', borderRadius: 'var(--radius-md)' }}>
          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Delivery Engine:</span>
            <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6, marginTop: 2 }}>
              <span
                style={{
                  fontSize: '0.72rem',
                  padding: '2px 8px',
                  borderRadius: 4,
                  fontWeight: 800,
                  backgroundColor: emailStatus?.status_label?.includes('SMTP') ? 'rgba(27, 166, 114, 0.15)' : 'rgba(225, 29, 72, 0.15)',
                  color: emailStatus?.status_label?.includes('SMTP') ? 'var(--success)' : '#E11D48',
                }}
              >
                {emailStatus?.status_label || 'Detecting backend...'}
              </span>
            </div>
          </div>

          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>SMTP Host & Port:</span>
            <div style={{ fontFamily: 'monospace', fontWeight: 700, fontSize: '0.85rem', marginTop: 2 }}>
              {emailStatus?.host || 'localhost'}:{emailStatus?.port || 587} {emailStatus?.use_tls ? '(TLS)' : emailStatus?.use_ssl ? '(SSL)' : ''}
            </div>
          </div>

          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Authenticated User:</span>
            <div style={{ fontFamily: 'monospace', fontWeight: 700, fontSize: '0.85rem', marginTop: 2 }}>
              {emailStatus?.user_masked || '<unauthenticated>'}
            </div>
          </div>

          <div>
            <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Default Sender (From):</span>
            <div style={{ fontFamily: 'monospace', fontSize: '0.78rem', color: 'var(--ink)', wordBreak: 'break-all', marginTop: 2 }}>
              {emailStatus?.default_from_email || 'FoodZo <noreply@foodzo.com>'}
            </div>
          </div>
        </div>
      </Card>

      {/* Send Test SMS Modal */}
      {testModalOpen && (
        <Modal
          open={true}
          onClose={() => setTestModalOpen(false)}
          title="Send Test SMS Notification"
        >
          <form onSubmit={handleSendTestSms} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ backgroundColor: 'rgba(59, 130, 246, 0.08)', padding: '0.75rem', borderRadius: 'var(--radius-md)', fontSize: '0.78rem', color: 'var(--ink)' }}>
              <strong>Rate Limiting:</strong> Super administrators are limited to a maximum of <strong>3 test SMS dispatches per hour</strong> to protect API quota.
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Recipient Phone Number (E.164 with country code):
              </label>
              <Input
                placeholder="e.g. +919876543210 or 9876543210"
                value={testPhone}
                onChange={(e) => setTestPhone(e.target.value)}
                autoFocus
              />
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Test Message Body (GSM-7 characters only):
              </label>
              <textarea
                rows={3}
                value={testMessage}
                onChange={(e) => setTestMessage(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.85rem' }}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button variant="outline" size="sm" type="button" onClick={() => setTestModalOpen(false)}>
                Cancel
              </Button>
              <Button variant="primary" size="sm" type="submit" loading={sendingTest} disabled={!testPhone.trim() || sendingTest}>
                Send Test SMS
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Send Test Email Modal */}
      {testEmailModalOpen && (
        <Modal
          open={true}
          onClose={() => setTestEmailModalOpen(false)}
          title="Send Test Email Notification"
        >
          <form onSubmit={handleSendTestEmail} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ backgroundColor: 'rgba(59, 130, 246, 0.08)', padding: '0.75rem', borderRadius: 'var(--radius-md)', fontSize: '0.78rem', color: 'var(--ink)' }}>
              <strong>Rate Limiting:</strong> Super administrators are limited to a maximum of <strong>3 test email dispatches per hour</strong> to prevent SMTP provider throttling.
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Recipient Email Address:
              </label>
              <Input
                type="email"
                placeholder="e.g. admin@example.com"
                value={testEmailAddress}
                onChange={(e) => setTestEmailAddress(e.target.value)}
                autoFocus
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button variant="outline" size="sm" type="button" onClick={() => setTestEmailModalOpen(false)}>
                Cancel
              </Button>
              <Button variant="primary" size="sm" type="submit" loading={sendingTestEmail} disabled={!testEmailAddress.trim() || sendingTestEmail}>
                Send Test Email
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* SMS Template Editor Modal */}
      {templatesModalOpen && (
        <Modal
          open={true}
          onClose={() => setTemplatesModalOpen(false)}
          title="SMS Template Manager"
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--muted)' }}>
              Customize GSM-7 SMS copy for order life cycle events. Placeholders like <code>{'{{order_id}}'}</code> and <code>{'{{customer_name}}'}</code> are replaced automatically.
            </p>

            {/* Template Selector */}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {templatesList.map((tmpl) => (
                <button
                  key={tmpl.event}
                  type="button"
                  onClick={() => handleSelectTemplate(tmpl)}
                  style={{
                    padding: '0.35rem 0.65rem',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.78rem',
                    fontWeight: 600,
                    border: '1px solid var(--border)',
                    backgroundColor: selectedTemplateEvent === tmpl.event ? 'var(--primary)' : 'var(--bg)',
                    color: selectedTemplateEvent === tmpl.event ? '#fff' : 'var(--ink)',
                    cursor: 'pointer',
                  }}
                >
                  {tmpl.label || tmpl.event}
                  {tmpl.is_customized && ' *'}
                </button>
              ))}
            </div>

            {/* Editor Textarea */}
            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Template Content:
              </label>
              <textarea
                rows={4}
                value={templateBody}
                onChange={(e) => setTemplateBody(e.target.value)}
                style={{ width: '100%', padding: '0.5rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', background: 'var(--bg)', fontSize: '0.85rem', fontFamily: 'monospace' }}
              />
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', color: 'var(--muted)', marginTop: 4 }}>
                <span>{templateBody.length} characters (GSM-7 target &lt; 160)</span>
                <span>Do not insert Unicode emoji to maintain single-segment billing</span>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.5rem' }}>
              <Button
                variant="outline"
                size="sm"
                icon={<RotateCcw size={13} />}
                onClick={handleRestoreTemplateDefault}
              >
                Restore Default
              </Button>

              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <Button variant="outline" size="sm" onClick={() => setTemplatesModalOpen(false)}>
                  Done
                </Button>
                <Button variant="primary" size="sm" onClick={handleSaveTemplate} loading={savingTemplate}>
                  Save Template
                </Button>
              </div>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
