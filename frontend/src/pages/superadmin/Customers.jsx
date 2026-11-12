import React, { useState, useEffect } from 'react';
import { Users, Search, ShieldAlert, ShieldCheck, Eye, RefreshCw, Wallet, ShoppingBag } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Customers() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  // Block/Unblock Action
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [actionType, setActionType] = useState(null); // 'block' | 'unblock'
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [revealedPhones, setRevealedPhones] = useState({});

  const fetchCustomers = async () => {
    try {
      setLoading(true);
      const res = await api.get('superadmin/customers/');
      const list = res.data.results || res.data.customers || (Array.isArray(res.data) ? res.data : []);
      setCustomers(list);
    } catch {
      toast.error('Failed to load customers.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCustomers();
  }, []);

  const handleRevealPhone = async (customerId) => {
    const r = prompt('Audited Reason for revealing customer phone:');
    if (!r || !r.trim()) {
      toast.error('Reason is required.');
      return;
    }
    try {
      const res = await api.post(`superadmin/customers/${customerId}/reveal-phone/`, { reason: r.trim() });
      setRevealedPhones((prev) => ({ ...prev, [customerId]: res.data.phone }));
      toast.success('Customer phone unmasked.');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reveal phone.');
    }
  };

  const handleToggleBlock = async () => {
    if (!reason.trim()) {
      toast.error('Reason is required.');
      return;
    }
    setSubmitting(true);
    try {
      if (actionType === 'block') {
        await api.post(`superadmin/customers/${selectedCustomer.id}/block/`, { reason: reason.trim() });
        toast.success(`Customer ${selectedCustomer.username} has been blocked.`);
      } else {
        await api.post(`superadmin/customers/${selectedCustomer.id}/unblock/`, { reason: reason.trim() });
        toast.success(`Customer ${selectedCustomer.username} unblocked.`);
      }
      setSelectedCustomer(null);
      setActionType(null);
      fetchCustomers();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Action failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const filtered = (Array.isArray(customers) ? customers : []).filter((c) => {
    const q = search.toLowerCase();
    return (
      c.username.toLowerCase().includes(q) ||
      (c.full_name || '').toLowerCase().includes(q) ||
      (c.email || '').toLowerCase().includes(q)
    );
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Customer Accounts</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Manage registered diner accounts, view order activity and FoodZo Cash wallet balances, and enforce account blocks.
          </p>
        </div>
        <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={fetchCustomers} disabled={loading}>
          Refresh
        </Button>
      </div>

      <Card style={{ padding: '0.85rem 1rem' }}>
        <Input
          data-testid="sa-customers-search"
          aria-label="Search Customers"
          placeholder="Search by username, full name, or email..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </Card>

      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
            <thead>
              <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem', textTransform: 'uppercase' }}>
                <th style={{ padding: '0.75rem 1rem' }}>User</th>
                <th style={{ padding: '0.75rem 1rem' }}>Phone</th>
                <th style={{ padding: '0.75rem 1rem' }}>Wallet Balance</th>
                <th style={{ padding: '0.75rem 1rem' }}>Orders Placed</th>
                <th style={{ padding: '0.75rem 1rem' }}>Status</th>
                <th style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No customer accounts found.
                  </td>
                </tr>
              ) : (
                filtered.map((c) => {
                  const phoneDisplay = revealedPhones[c.id] || c.phone;
                  return (
                    <tr key={c.id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.75rem 1rem' }}>
                        <div style={{ fontWeight: 700 }}>{c.full_name || c.username}</div>
                        <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>@{c.username} • {c.email}</div>
                      </td>
                      <td style={{ padding: '0.75rem 1rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          <span>{phoneDisplay}</span>
                          {!revealedPhones[c.id] && (
                            <button
                              type="button"
                              onClick={() => handleRevealPhone(c.id)}
                              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--primary)' }}
                            >
                              <Eye size={13} />
                            </button>
                          )}
                        </div>
                      </td>
                      <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
                          <Wallet size={13} color="var(--primary)" /> ₹{c.wallet_balance || 0}
                        </span>
                      </td>
                      <td style={{ padding: '0.75rem 1rem' }}>{c.order_count || c.orders_count || 0}</td>
                      <td style={{ padding: '0.75rem 1rem' }}>
                        <Badge variant={c.is_blocked ? 'danger' : 'success'}>
                          {c.is_blocked ? 'BLOCKED' : 'ACTIVE'}
                        </Badge>
                      </td>
                      <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                        <div style={{ display: 'flex', gap: '0.35rem', justifyContent: 'flex-end' }}>
                          <Button
                            variant="outline"
                            size="sm"
                            data-testid="sa-customers-credit-wallet"
                            aria-label="Adjust Customer Wallet"
                            onClick={async () => {
                              const amount = prompt(`Enter amount to credit to ${c.username}'s wallet (₹):`, '100');
                              if (!amount || isNaN(Number(amount))) return;
                              const r = prompt('Audited Reason for wallet adjustment:');
                              if (!r || !r.trim()) return toast.error('Reason required.');
                              try {
                                await api.post(`superadmin/customers/${c.id}/wallet-adjust/`, { amount: Number(amount), reason: r.trim() });
                                toast.success(`Credited ₹${amount} to ${c.username}`);
                                fetchCustomers();
                              } catch (err) {
                                toast.error(err.response?.data?.detail || 'Failed to adjust wallet.');
                              }
                            }}
                          >
                            Credit
                          </Button>
                          {c.is_blocked ? (
                            <Button
                              variant="outline"
                              size="sm"
                              data-testid="sa-customers-suspend"
                              aria-label="Unblock Customer Account"
                              onClick={() => {
                                setSelectedCustomer(c);
                                setActionType('unblock');
                                setReason('');
                              }}
                            >
                              Unblock
                            </Button>
                          ) : (
                            <Button
                              variant="danger"
                              size="sm"
                              data-testid="sa-customers-suspend"
                              aria-label="Suspend Customer Account"
                              onClick={() => {
                                setSelectedCustomer(c);
                                setActionType('block');
                                setReason('');
                              }}
                            >
                              Block
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Block/Unblock Modal */}
      {selectedCustomer && (
        <Modal
          open={true}
          onClose={() => setSelectedCustomer(null)}
          title={`${actionType === 'block' ? 'Block' : 'Unblock'} Customer @${selectedCustomer.username}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--ink)' }}>
              {actionType === 'block'
                ? 'Blocking this customer prevents them from placing new orders and accessing checkout.'
                : 'Unblocking this customer restores full ordering access.'}
            </p>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Audited Reason (Mandatory):
              </label>
              <Input
                placeholder="Explain the reason for account suspension/reactivation..."
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setSelectedCustomer(null)}>
                Cancel
              </Button>
              <Button
                variant={actionType === 'block' ? 'danger' : 'primary'}
                size="sm"
                onClick={handleToggleBlock}
                disabled={submitting || !reason.trim()}
              >
                {submitting ? 'Updating...' : `Confirm ${actionType === 'block' ? 'Block' : 'Unblock'}`}
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
