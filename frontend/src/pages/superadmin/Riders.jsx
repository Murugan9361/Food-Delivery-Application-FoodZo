import React, { useState, useEffect } from 'react';
import { Bike, Search, CheckCircle, XCircle, AlertTriangle, Eye, RefreshCw, Power } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Riders() {
  const [riders, setRiders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [filterOnline, setFilterOnline] = useState('');
  const [filterApproval, setFilterApproval] = useState('');

  // Action & Reveal Phone Modals
  const [actionModal, setActionModal] = useState({ open: false, type: '', rider: null });
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [unmaskedPhones, setUnmaskedPhones] = useState({});

  const fetchRiders = async () => {
    setLoading(true);
    try {
      let url = 'superadmin/riders/?page_size=30';
      if (filterOnline) url += `&online=${filterOnline}`;
      if (filterApproval) url += `&approval=${filterApproval}`;
      const res = await api.get(url);
      setRiders(res.data.results || []);
    } catch {
      toast.error('Failed to load riders');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRiders();
  }, [filterOnline, filterApproval]);

  const handleAction = async () => {
    if (!reason.trim()) {
      toast.error('A non-empty reason is required for every admin action.');
      return;
    }
    setSubmitting(true);
    const { type, rider } = actionModal;
    try {
      if (type === 'APPROVE') {
        await api.post(`superadmin/riders/${rider.id}/approve/`, { reason });
        toast.success(`Approved rider ${rider.username}`);
      } else if (type === 'SUSPEND') {
        await api.post(`superadmin/riders/${rider.id}/suspend/`, { reason });
        toast.success(`Suspended rider ${rider.username}`);
      } else if (type === 'REACTIVATE') {
        await api.post(`superadmin/riders/${rider.id}/reactivate/`, { reason });
        toast.success(`Reactivated rider ${rider.username}`);
      } else if (type === 'FORCE_OFFLINE') {
        await api.post(`superadmin/riders/${rider.id}/force-offline/`, { reason });
        toast.success(`Forced ${rider.username} offline`);
      } else if (type === 'REVEAL_PHONE') {
        const res = await api.post(`superadmin/riders/${rider.id}/reveal-phone/`, { reason });
        setUnmaskedPhones((prev) => ({ ...prev, [rider.id]: res.data.phone }));
        toast.success('Phone unmasked and logged in audit trail');
      }
      setActionModal({ open: false, type: '', rider: null });
      setReason('');
      fetchRiders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Action failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, margin: 0 }}>Fleet & Delivery Partners</h1>
          <p style={{ margin: '0.2rem 0 0', color: 'var(--muted)', fontSize: '0.85rem' }}>
            Rider onboarding, vehicle verification, live GPS status, and fleet safety
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <input
            type="text"
            data-testid="sa-riders-search"
            aria-label="Search Riders"
            placeholder="Search rider..."
            value={search || ''}
            onChange={(e) => setSearch && setSearch(e.target.value)}
            style={{
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
            }}
          />
          <select
            value={filterOnline}
            onChange={(e) => setFilterOnline(e.target.value)}
            style={{
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
            }}
          >
            <option value="">All Online States</option>
            <option value="true">Online Now</option>
            <option value="false">Offline</option>
          </select>

          <select
            value={filterApproval}
            onChange={(e) => setFilterApproval(e.target.value)}
            style={{
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
            }}
          >
            <option value="">All Approvals</option>
            <option value="APPROVED">Approved</option>
            <option value="PENDING">Pending</option>
            <option value="SUSPENDED">Suspended</option>
          </select>

          <Button size="sm" variant="ghost" onClick={fetchRiders}>
            <RefreshCw size={15} />
          </Button>
        </div>
      </div>

      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem' }}>
                <th style={{ padding: '0.75rem 1rem' }}>RIDER</th>
                <th style={{ padding: '0.75rem 1rem' }}>PHONE</th>
                <th style={{ padding: '0.75rem 1rem' }}>APPROVAL</th>
                <th style={{ padding: '0.75rem 1rem' }}>ONLINE STATE</th>
                <th style={{ padding: '0.75rem 1rem' }}>VEHICLE</th>
                <th style={{ padding: '0.75rem 1rem' }}>GPS FRESHNESS</th>
                <th style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>ACTIONS</th>
              </tr>
            </thead>
            <tbody>
              {riders.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No delivery partners registered
                  </td>
                </tr>
              ) : (
                riders.map((rd) => (
                  <tr key={rd.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>
                      {rd.username}
                      <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 400 }}>{rd.full_name}</div>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      {unmaskedPhones[rd.id] ? (
                        <strong style={{ color: '#10B981' }}>{unmaskedPhones[rd.id]}</strong>
                      ) : (
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <span>{rd.phone}</span>
                          <button
                            onClick={() => setActionModal({ open: true, type: 'REVEAL_PHONE', rider: rd })}
                            data-testid="sa-riders-reveal-phone"
                            aria-label="Reveal Protected Rider Phone"
                            title="Audit-logged phone unmasking"
                            style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 2, color: 'var(--primary)' }}
                          >
                            <Eye size={13} />
                          </button>
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <Badge variant={rd.approval_status === 'APPROVED' ? 'success' : rd.approval_status === 'SUSPENDED' ? 'danger' : 'warning'}>
                        {rd.approval_status}
                      </Badge>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <span style={{ fontSize: '0.78rem', fontWeight: 700, color: rd.is_online ? '#10B981' : 'var(--muted)' }}>
                        {rd.is_online ? (rd.is_busy ? '🟡 Delivering' : '🟢 Available') : '⚪ Offline'}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>{rd.vehicle_type} ({rd.vehicle_number || 'TN-XX'})</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <span style={{ fontSize: '0.75rem', fontWeight: 700, color: rd.is_stale ? '#EF4444' : '#10B981' }}>
                        {rd.is_stale ? 'GPS Stale (>60s)' : 'Live Signal'}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                      <div style={{ display: 'flex', gap: '0.35rem', justifyContent: 'flex-end' }}>
                        {rd.approval_status !== 'APPROVED' && (
                          <Button
                            size="sm"
                            variant="success"
                            data-testid="sa-riders-approve"
                            aria-label="Approve Rider"
                            onClick={() => setActionModal({ open: true, type: 'APPROVE', rider: rd })}
                          >
                            Approve
                          </Button>
                        )}
                        {rd.approval_status === 'APPROVED' && (
                          <Button
                            size="sm"
                            variant="danger"
                            data-testid="sa-riders-suspend"
                            aria-label="Suspend Rider"
                            onClick={() => setActionModal({ open: true, type: 'SUSPEND', rider: rd })}
                          >
                            Suspend
                          </Button>
                        )}
                        {rd.approval_status === 'SUSPENDED' && (
                          <Button
                            size="sm"
                            variant="outline"
                            data-testid="sa-riders-approve"
                            aria-label="Reactivate Rider"
                            onClick={() => setActionModal({ open: true, type: 'REACTIVATE', rider: rd })}
                          >
                            Reactivate
                          </Button>
                        )}
                        {rd.is_online && (
                          <Button
                            size="sm"
                            variant="ghost"
                            data-testid="sa-riders-force-offline"
                            aria-label="Force Rider Offline"
                            onClick={() => setActionModal({ open: true, type: 'FORCE_OFFLINE', rider: rd })}
                          >
                            Offline
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Action Modal */}
      <Modal
        isOpen={actionModal.open}
        onClose={() => setActionModal({ open: false, type: '', rider: null })}
        title={`Admin Action: ${actionModal.type} Rider`}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <div>
            Target: <strong>{actionModal.rider?.username}</strong>
          </div>

          <div>
            <label style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 4, display: 'block' }}>
              Mandatory Admin Reason <span style={{ color: '#EF4444' }}>*</span>
            </label>
            <textarea
              rows={3}
              placeholder="State clear reason for security audit trail..."
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              style={{
                width: '100%',
                padding: '0.5rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                backgroundColor: 'var(--bg)',
                color: 'var(--ink)',
                fontSize: '0.85rem',
              }}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            <Button variant="ghost" onClick={() => setActionModal({ open: false, type: '', rider: null })}>
              Cancel
            </Button>
            <Button variant="primary" loading={submitting} onClick={handleAction}>
              Execute Action
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
