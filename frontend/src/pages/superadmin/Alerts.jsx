import React, { useState, useEffect } from 'react';
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, RefreshCw, Filter } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Alerts() {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('OPEN'); // 'ALL' | 'OPEN' | 'ACKNOWLEDGED' | 'RESOLVED'
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [actionType, setActionType] = useState(null); // 'acknowledge' | 'resolve'
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const fetchAlerts = async () => {
    try {
      setLoading(true);
      const params = statusFilter === 'ALL' ? {} : { status: statusFilter };
      const res = await api.get('superadmin/alerts/', { params });
      const list = res.data.results || res.data.alerts || (Array.isArray(res.data) ? res.data : []);
      setAlerts(list);
    } catch {
      toast.error('Failed to load alerts.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [statusFilter]);

  const handleAction = async () => {
    setSubmitting(true);
    try {
      if (actionType === 'acknowledge') {
        await api.post(`superadmin/alerts/${selectedAlert.id}/acknowledge/`);
        toast.success('Alert marked as acknowledged.');
      } else {
        await api.post(`superadmin/alerts/${selectedAlert.id}/resolve/`, { notes: notes.trim() });
        toast.success('Alert marked as resolved.');
      }
      setSelectedAlert(null);
      setActionType(null);
      fetchAlerts();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update alert.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>System Anomaly Alerts</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Real-time automated alerts for stuck orders, unassigned kitchen orders, offline riders, and OTP lockouts.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          data-testid="sa-alerts-refresh"
          aria-label="Refresh Alerts Feed"
          icon={<RefreshCw size={14} />}
          onClick={fetchAlerts}
          disabled={loading}
        >
          Refresh
        </Button>
      </div>

      <div style={{ display: 'flex', gap: '0.35rem' }}>
        {['OPEN', 'ACKNOWLEDGED', 'RESOLVED', 'ALL'].map((st) => (
          <button
            key={st}
            onClick={() => setStatusFilter(st)}
            style={{
              padding: '0.4rem 0.85rem',
              borderRadius: 'var(--radius-sm)',
              border: 'none',
              backgroundColor: statusFilter === st ? 'var(--primary)' : 'var(--surface)',
              color: statusFilter === st ? '#fff' : 'var(--ink)',
              fontSize: '0.78rem',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            {st}
          </button>
        ))}
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        {alerts.length === 0 ? (
          <Card style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
            No alerts in {statusFilter} status. Systems operational.
          </Card>
        ) : (
          alerts.map((a) => (
            <Card
              key={a.id}
              style={{
                padding: '1rem',
                borderLeft: `4px solid ${
                  a.severity === 'CRITICAL' ? 'var(--danger)' : a.severity === 'HIGH' ? '#f59e0b' : 'var(--primary)'
                }`,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '1rem',
                flexWrap: 'wrap',
              }}
            >
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                  <Badge variant={a.severity === 'CRITICAL' ? 'danger' : 'primary'}>{a.severity}</Badge>
                  <span style={{ fontWeight: 800, fontSize: '0.88rem' }}>{a.type || a.alert_type}</span>
                  <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
                    {new Date(a.created_at).toLocaleString()}
                  </span>
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--ink)' }}>{a.message}</div>
                {a.order_id && (
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
                    Referenced Order: <strong>#{a.order_id}</strong>
                  </div>
                )}
              </div>

              <div style={{ display: 'flex', gap: '0.4rem' }}>
                {a.status === 'OPEN' && (
                  <Button
                    variant="outline"
                    size="sm"
                    data-testid="sa-alerts-dismiss"
                    aria-label="Acknowledge or Dismiss Alert"
                    onClick={() => {
                      setSelectedAlert(a);
                      setActionType('acknowledge');
                    }}
                  >
                    Acknowledge
                  </Button>
                )}
                {a.status !== 'RESOLVED' && (
                  <Button
                    variant="primary"
                    size="sm"
                    data-testid="sa-alerts-resolve"
                    aria-label="Resolve System Alert"
                    onClick={() => {
                      setSelectedAlert(a);
                      setActionType('resolve');
                      setNotes('');
                    }}
                  >
                    Resolve
                  </Button>
                )}
              </div>
            </Card>
          ))
        )}
      </div>

      {selectedAlert && (
        <Modal
          open={true}
          onClose={() => setSelectedAlert(null)}
          title={`${actionType === 'acknowledge' ? 'Acknowledge' : 'Resolve'} Alert #${selectedAlert.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem' }}>{selectedAlert.message}</p>
            {actionType === 'resolve' && (
              <div>
                <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                  Resolution Notes:
                </label>
                <Input
                  placeholder="e.g. Order reassigned to new rider and dispatched..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>
            )}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setSelectedAlert(null)}>
                Cancel
              </Button>
              <Button variant="primary" size="sm" onClick={handleAction} disabled={submitting}>
                {submitting ? 'Updating...' : `Confirm ${actionType}`}
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
