import React, { useState, useEffect } from 'react';
import { Store, Search, Filter, CheckCircle2, XCircle, AlertTriangle, RefreshCw, Edit3 } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import Input from '../../components/ui/Input';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Restaurants() {
  const [restaurants, setRestaurants] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  // Action Modal State
  const [actionModal, setActionModal] = useState({ open: false, type: '', restaurant: null });
  const [reason, setReason] = useState('');
  const [commissionVal, setCommissionVal] = useState('15');
  const [submitting, setSubmitting] = useState(false);

  const fetchRestaurants = async () => {
    setLoading(true);
    try {
      let url = 'superadmin/restaurants/?page_size=30';
      if (search) url += `&search=${encodeURIComponent(search)}`;
      if (statusFilter) url += `&status=${statusFilter}`;
      const res = await api.get(url);
      setRestaurants(res.data.results || []);
    } catch {
      toast.error('Failed to load restaurants');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRestaurants();
  }, [search, statusFilter]);

  const handleAction = async () => {
    if (!reason.trim()) {
      toast.error('A non-empty reason is required for every admin action.');
      return;
    }
    setSubmitting(true);
    const { type, restaurant } = actionModal;
    try {
      if (type === 'APPROVE') {
        await api.post(`superadmin/restaurants/${restaurant.id}/approve/`, { reason });
        toast.success(`Approved ${restaurant.name}`);
      } else if (type === 'SUSPEND') {
        await api.post(`superadmin/restaurants/${restaurant.id}/suspend/`, { reason });
        toast.success(`Suspended ${restaurant.name}`);
      } else if (type === 'REACTIVATE') {
        await api.post(`superadmin/restaurants/${restaurant.id}/reactivate/`, { reason });
        toast.success(`Reactivated ${restaurant.name}`);
      } else if (type === 'COMMISSION') {
        await api.post(`superadmin/restaurants/${restaurant.id}/commission/`, {
          commission_percent: parseFloat(commissionVal),
          reason
        });
        toast.success(`Commission updated to ${commissionVal}%`);
      }
      setActionModal({ open: false, type: '', restaurant: null });
      setReason('');
      fetchRestaurants();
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
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, margin: 0 }}>Restaurant Partners</h1>
          <p style={{ margin: '0.2rem 0 0', color: 'var(--muted)', fontSize: '0.85rem' }}>
            Merchant verification, operational governance, and commission overrides
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <div style={{ position: 'relative' }}>
            <Search size={15} style={{ position: 'absolute', left: 10, top: 11, color: 'var(--muted)' }} />
            <input
              type="text"
              placeholder="Search partner..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{
                padding: '0.45rem 0.85rem 0.45rem 2rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                backgroundColor: 'var(--surface)',
                color: 'var(--ink)',
                fontSize: '0.85rem',
              }}
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
            }}
          >
            <option value="">All Statuses</option>
            <option value="APPROVED">Approved</option>
            <option value="PENDING">Pending</option>
            <option value="SUSPENDED">Suspended</option>
          </select>

          <Button size="sm" variant="ghost" onClick={fetchRestaurants}>
            <RefreshCw size={15} />
          </Button>
        </div>
      </div>

      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem' }}>
                <th style={{ padding: '0.75rem 1rem' }}>RESTAURANT</th>
                <th style={{ padding: '0.75rem 1rem' }}>OWNER</th>
                <th style={{ padding: '0.75rem 1rem' }}>STATUS</th>
                <th style={{ padding: '0.75rem 1rem' }}>CUISINE</th>
                <th style={{ padding: '0.75rem 1rem' }}>COMMISSION</th>
                <th style={{ padding: '0.75rem 1rem' }}>OPEN FOR ORDERS</th>
                <th style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>ACTIONS</th>
              </tr>
            </thead>
            <tbody>
              {restaurants.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No restaurant partners found
                  </td>
                </tr>
              ) : (
                restaurants.map((r) => (
                  <tr key={r.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>
                      {r.name}
                      <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 400 }}>{r.address}</div>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>{r.owner || '—'}</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <Badge variant={r.approval_status === 'APPROVED' ? 'success' : r.approval_status === 'SUSPENDED' ? 'danger' : 'warning'}>
                        {r.approval_status}
                      </Badge>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>{r.cuisine}</td>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>{r.commission_percent}%</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <span style={{ fontSize: '0.75rem', fontWeight: 700, color: r.is_accepting_orders ? '#10B981' : '#EF4444' }}>
                        {r.is_accepting_orders ? 'Online' : 'Paused'}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                      <div style={{ display: 'flex', gap: '0.35rem', justifyContent: 'flex-end' }}>
                        {r.approval_status !== 'APPROVED' && (
                          <Button size="sm" variant="success" onClick={() => setActionModal({ open: true, type: 'APPROVE', restaurant: r })}>
                            Approve
                          </Button>
                        )}
                        {r.approval_status === 'APPROVED' && (
                          <Button size="sm" variant="danger" onClick={() => setActionModal({ open: true, type: 'SUSPEND', restaurant: r })}>
                            Suspend
                          </Button>
                        )}
                        {r.approval_status === 'SUSPENDED' && (
                          <Button size="sm" variant="outline" onClick={() => setActionModal({ open: true, type: 'REACTIVATE', restaurant: r })}>
                            Reactivate
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setCommissionVal(String(r.commission_percent));
                            setActionModal({ open: true, type: 'COMMISSION', restaurant: r });
                          }}
                        >
                          Commission
                        </Button>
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
        onClose={() => setActionModal({ open: false, type: '', restaurant: null })}
        title={`Admin Action: ${actionModal.type} Restaurant`}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <div>
            Target: <strong>{actionModal.restaurant?.name}</strong>
          </div>

          {actionModal.type === 'COMMISSION' && (
            <div>
              <label style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 4, display: 'block' }}>
                Commission Percentage (0% - 40%)
              </label>
              <Input
                type="number"
                min="0"
                max="40"
                step="0.5"
                value={commissionVal}
                onChange={(e) => setCommissionVal(e.target.value)}
              />
            </div>
          )}

          <div>
            <label style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 4, display: 'block' }}>
              Mandatory Admin Reason <span style={{ color: '#EF4444' }}>*</span>
            </label>
            <textarea
              rows={3}
              placeholder="State clear operational reason for audit trail..."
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
            <Button variant="ghost" onClick={() => setActionModal({ open: false, type: '', restaurant: null })}>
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
