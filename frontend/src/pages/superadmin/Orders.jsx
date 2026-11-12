import React, { useState, useEffect } from 'react';
import {
  ShoppingBag, Search, Filter, RefreshCw, UserCheck, AlertTriangle,
  X, Check, Clock, MapPin, Bike, Phone, Eye, ShieldAlert, ArrowRight,
  Bell, Mail, Smartphone
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Orders() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');

  // Order Details Modal
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [orderTimeline, setOrderTimeline] = useState([]);
  const [orderNotifications, setOrderNotifications] = useState({ sms_logs: [], email_logs: [] });

  // Trace Flow State
  const [traceModalOpen, setTraceModalOpen] = useState(false);
  const [traceLoading, setTraceLoading] = useState(false);
  const [traceData, setTraceData] = useState(null);

  const openOrderTrace = async (order) => {
    setSelectedOrder(order);
    setTraceModalOpen(true);
    setTraceLoading(true);
    try {
      const res = await api.get(`superadmin/orders/${order.id}/trace/`);
      setTraceData(res.data);
    } catch {
      toast.error('Failed to load order trace.');
    } finally {
      setTraceLoading(false);
    }
  };

  // Actions
  const [actionType, setActionType] = useState(null); // 'cancel' | 'force-complete' | 'reassign'
  const [actionReason, setActionReason] = useState('');
  const [submittingAction, setSubmittingAction] = useState(false);

  // Reassignment & Nearby Riders State
  const [nearbyRiders, setNearbyRiders] = useState([]);
  const [loadingNearby, setLoadingNearby] = useState(false);
  const [radius, setRadius] = useState(5);
  const [around, setAround] = useState('restaurant'); // 'restaurant' | 'customer' | 'both'
  const [selectedRiderId, setSelectedRiderId] = useState(null);
  const [revealedPhones, setRevealedPhones] = useState({});

  const fetchOrders = async () => {
    try {
      setLoading(true);
      const res = await api.get('superadmin/orders/');
      const list = res.data.results || res.data.orders || (Array.isArray(res.data) ? res.data : []);
      setOrders(list);
    } catch {
      toast.error('Failed to load orders.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
  }, []);

  const openOrderDetails = async (order) => {
    setSelectedOrder(order);
    try {
      const res = await api.get(`superadmin/orders/${order.id}/`);
      setOrderTimeline(res.data.timeline || res.data.events || []);
    } catch {
      setOrderTimeline([]);
    }

    try {
      const notifRes = await api.get(`superadmin/orders/${order.id}/notifications/`);
      setOrderNotifications(notifRes.data || { sms_logs: [], email_logs: [] });
    } catch {
      setOrderNotifications({ sms_logs: [], email_logs: [] });
    }
  };

  const openReassignModal = async (order) => {
    setSelectedOrder(order);
    setSelectedRiderId(null);
    setActionType('reassign');
    setActionReason('');
    fetchNearbyRiders(order.id, radius, around);
  };

  const fetchNearbyRiders = async (orderId, rad, arnd) => {
    setLoadingNearby(true);
    try {
      const res = await api.get(`superadmin/orders/${orderId}/nearby-riders/`, {
        params: { radius: rad, around: arnd }
      });
      setNearbyRiders(res.data.riders || []);
    } catch {
      setNearbyRiders([]);
      toast.error('Failed to query nearby active riders.');
    } finally {
      setLoadingNearby(false);
    }
  };

  const handleRevealPhone = async (riderId) => {
    const reason = prompt('Audited Reason for revealing rider phone:');
    if (!reason || !reason.trim()) {
      toast.error('Reason is required to reveal rider phone.');
      return;
    }
    try {
      const res = await api.post(`superadmin/riders/${riderId}/reveal-phone/`, { reason: reason.trim() });
      setRevealedPhones((prev) => ({ ...prev, [riderId]: res.data.phone }));
      toast.success('Rider phone unmasked.');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reveal phone.');
    }
  };

  const handleExecuteAction = async () => {
    if (!actionReason.trim()) {
      toast.error('A non-empty reason is required for administrative audit.');
      return;
    }

    setSubmittingAction(true);
    try {
      if (actionType === 'reassign') {
        if (!selectedRiderId) {
          toast.error('Please select an eligible rider to assign.');
          setSubmittingAction(false);
          return;
        }
        await api.post(`superadmin/orders/${selectedOrder.id}/reassign-rider/`, {
          rider_id: selectedRiderId,
          reason: actionReason.trim()
        });
        toast.success(`Order #${selectedOrder.id} successfully reassigned!`);
      } else if (actionType === 'cancel') {
        await api.post(`superadmin/orders/${selectedOrder.id}/cancel/`, {
          reason: actionReason.trim()
        });
        toast.success(`Order #${selectedOrder.id} cancelled with refund.`);
      } else if (actionType === 'force-complete') {
        await api.post(`superadmin/orders/${selectedOrder.id}/force-complete/`, {
          reason: actionReason.trim()
        });
        toast.success(`Order #${selectedOrder.id} delivered via OTP bypass override.`);
      }

      setActionType(null);
      setSelectedOrder(null);
      fetchOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || err.response?.data?.error || 'Action failed.');
    } finally {
      setSubmittingAction(false);
    }
  };

  const filteredOrders = orders.filter((o) => {
    const matchesStatus = statusFilter === 'ALL' || o.status === statusFilter;
    const matchesSearch =
      search === '' ||
      String(o.id).includes(search) ||
      (o.customer || o.user?.username || '').toLowerCase().includes(search.toLowerCase()) ||
      (o.restaurant || o.restaurant_name || '').toLowerCase().includes(search.toLowerCase());
    return matchesStatus && matchesSearch;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Orders Dispatch & Intervention</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Monitor active fulfillment, track timelines, reassign online riders, and perform audited overrides.
          </p>
        </div>
        <Button variant="outline" size="sm" icon={<RefreshCw size={14} />} onClick={fetchOrders} disabled={loading}>
          Refresh
        </Button>
      </div>

      {/* Filter Bar */}
      <Card style={{ padding: '0.85rem 1rem', display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <div style={{ flex: 1, minWidth: 200, position: 'relative' }}>
          <Input
            placeholder="Search order ID, diner username, or restaurant..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div style={{ display: 'flex', gap: '0.35rem', overflowX: 'auto' }}>
          {['ALL', 'PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              style={{
                padding: '0.4rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                backgroundColor: statusFilter === st ? 'var(--primary)' : 'var(--bg)',
                color: statusFilter === st ? '#fff' : 'var(--ink)',
                fontSize: '0.75rem',
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              {st}
            </button>
          ))}
        </div>
      </Card>

      {/* Orders Table */}
      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', fontSize: '0.85rem' }}>
            <thead>
              <tr style={{ backgroundColor: 'var(--bg)', borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem', textTransform: 'uppercase' }}>
                <th style={{ padding: '0.75rem 1rem' }}>Order</th>
                <th style={{ padding: '0.75rem 1rem' }}>Restaurant</th>
                <th style={{ padding: '0.75rem 1rem' }}>Customer</th>
                <th style={{ padding: '0.75rem 1rem' }}>Rider</th>
                <th style={{ padding: '0.75rem 1rem' }}>Total</th>
                <th style={{ padding: '0.75rem 1rem' }}>Status</th>
                <th style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredOrders.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No orders matching selected criteria.
                  </td>
                </tr>
              ) : (
                filteredOrders.map((o) => (
                  <tr key={o.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>
                      #{o.id}
                      {o.is_stuck && (
                        <span style={{ marginLeft: 6, color: 'var(--danger)', fontSize: '0.7rem', fontWeight: 800 }}>
                          [STUCK]
                        </span>
                      )}
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>{o.restaurant || o.restaurant_name || 'N/A'}</td>
                    <td style={{ padding: '0.75rem 1rem' }}>{o.customer || o.user?.username || 'Diner'}</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      {o.rider || o.delivery_partner?.username ? (
                        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
                          <Bike size={13} color="var(--primary)" />
                          {o.rider || o.delivery_partner?.username}
                        </span>
                      ) : (
                        <span style={{ color: 'var(--muted)' }}>Unassigned</span>
                      )}
                    </td>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>₹{o.total}</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <Badge variant={o.status === 'DELIVERED' ? 'success' : o.status === 'CANCELLED' ? 'danger' : 'primary'}>
                        {o.status}
                      </Badge>
                    </td>
                    <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                      <div style={{ display: 'inline-flex', gap: '0.4rem' }}>
                        <Button variant="outline" size="sm" onClick={() => openOrderTrace(o)}>
                          Trace
                        </Button>
                        <Button variant="outline" size="sm" onClick={() => openOrderDetails(o)}>
                          Timeline
                        </Button>
                        {o.status !== 'DELIVERED' && o.status !== 'CANCELLED' && (
                          <>
                            <Button variant="outline" size="sm" icon={<Bike size={13} />} onClick={() => openReassignModal(o)}>
                              Reassign
                            </Button>
                            <Button
                              variant="danger"
                              size="sm"
                              onClick={() => {
                                setSelectedOrder(o);
                                setActionType('cancel');
                                setActionReason('');
                              }}
                            >
                              Cancel
                            </Button>
                          </>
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

      {/* Order Details / Timeline Modal */}
      {selectedOrder && actionType === null && (
        <Modal open={true} onClose={() => setSelectedOrder(null)} title={`Order #${selectedOrder.id} Inspection`}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.75rem', padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Restaurant:</span>
                <div style={{ fontWeight: 700 }}>{selectedOrder.restaurant || selectedOrder.restaurant_name}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Customer:</span>
                <div style={{ fontWeight: 700 }}>{selectedOrder.customer || selectedOrder.user?.username}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Current Status:</span>
                <div style={{ fontWeight: 700 }}>{selectedOrder.status}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Total Amount:</span>
                <div style={{ fontWeight: 700 }}>₹{selectedOrder.total}</div>
              </div>
            </div>

            <div>
              <h4 style={{ fontSize: '0.85rem', fontWeight: 800, margin: '0 0 0.5rem 0' }}>Status Timeline:</h4>
              {orderTimeline.length === 0 ? (
                <p style={{ color: 'var(--muted)', fontSize: '0.8rem' }}>No events recorded.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {orderTimeline.map((ev, i) => (
                    <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', fontSize: '0.8rem', padding: '0.4rem 0.6rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                      <Clock size={14} color="var(--primary)" />
                      <span style={{ fontWeight: 700 }}>{ev.status}</span>
                      <span style={{ color: 'var(--muted)', fontSize: '0.72rem', marginLeft: 'auto' }}>
                        {new Date(ev.created_at || ev.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Notifications Sent (SMS & Email) */}
            <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: '0.5rem' }}>
                <Bell size={14} color="var(--primary)" />
                <h4 style={{ fontSize: '0.85rem', fontWeight: 800, margin: 0 }}>Dispatched Notifications:</h4>
              </div>

              {(!orderNotifications?.sms_logs?.length && !orderNotifications?.email_logs?.length) ? (
                <p style={{ color: 'var(--muted)', fontSize: '0.8rem', margin: 0 }}>No notification dispatches recorded.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', maxHeight: 150, overflowY: 'auto' }}>
                  {orderNotifications?.sms_logs?.map((s) => (
                    <div key={`sms-${s.id}`} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.35rem 0.6rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <Smartphone size={13} color="var(--success)" />
                        <span style={{ fontWeight: 700 }}>SMS: {s.event}</span>
                        <span style={{ color: 'var(--muted)', fontFamily: 'monospace', fontSize: '0.75rem' }}>{s.to_phone}</span>
                      </div>
                      <span style={{ fontSize: '0.7rem', padding: '1px 5px', borderRadius: 4, fontWeight: 700, backgroundColor: s.status === 'DELIVERED' ? 'rgba(27,166,114,0.15)' : s.status === 'FAILED' ? 'rgba(225,29,72,0.15)' : 'rgba(59,130,246,0.15)', color: s.status === 'DELIVERED' ? 'var(--success)' : s.status === 'FAILED' ? '#E11D48' : '#2563EB' }}>
                        {s.status}
                      </span>
                    </div>
                  ))}
                  {orderNotifications?.email_logs?.map((e) => (
                    <div key={`em-${e.id}`} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.35rem 0.6rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <Mail size={13} color="#2563EB" />
                        <span style={{ fontWeight: 700 }}>Email: {e.event || e.subject}</span>
                        <span style={{ color: 'var(--muted)', fontFamily: 'monospace', fontSize: '0.75rem' }}>{e.recipient_email}</span>
                      </div>
                      <span style={{ fontSize: '0.7rem', padding: '1px 5px', borderRadius: 4, fontWeight: 700, backgroundColor: e.status === 'SENT' || e.status === 'DELIVERED' ? 'rgba(27,166,114,0.15)' : 'rgba(225,29,72,0.15)', color: e.status === 'SENT' || e.status === 'DELIVERED' ? 'var(--success)' : '#E11D48' }}>
                        {e.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
              <Button
                variant="outline"
                size="sm"
                style={{ width: '100%' }}
                onClick={() => openOrderTrace(selectedOrder)}
              >
                Inspect Order Flow Trace (H1..H10)
              </Button>
            </div>

            {selectedOrder.status === 'OUT_FOR_DELIVERY' && (
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                <Button
                  variant="outline"
                  size="sm"
                  style={{ width: '100%', borderColor: 'var(--danger)', color: 'var(--danger)' }}
                  onClick={() => {
                    setActionType('force-complete');
                    setActionReason('');
                  }}
                >
                  <ShieldAlert size={14} style={{ marginRight: 6 }} /> Emergency Delivery (Bypass OTP)
                </Button>
              </div>
            )}
          </div>
        </Modal>
      )}

      {/* Trace Flow Modal */}
      {traceModalOpen && selectedOrder && (
        <Modal
          open={true}
          onClose={() => {
            setTraceModalOpen(false);
            setTraceData(null);
          }}
          title={`Order #${selectedOrder.id} Flow Tracer (H1..H10)`}
        >
          {traceLoading ? (
            <div style={{ textAlign: 'center', padding: '2rem' }}>Loading trace...</div>
          ) : !traceData ? (
            <div style={{ textAlign: 'center', padding: '1rem' }}>No trace data available.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', maxHeight: '75vh', overflowY: 'auto' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.6rem 0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                <span style={{ fontWeight: 700, fontSize: '0.85rem' }}>Overall Flow Status:</span>
                <Badge variant={traceData.overall_status === 'PASS' ? 'success' : traceData.overall_status === 'FAIL' ? 'danger' : 'primary'}>
                  {traceData.overall_status}
                </Badge>
              </div>

              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', fontSize: '0.8rem', borderCollapse: 'collapse' }}>
                  <thead>
                    <tr style={{ borderBottom: '2px solid var(--border)', textAlign: 'left' }}>
                      <th style={{ padding: '0.4rem 0.6rem' }}>Hop</th>
                      <th style={{ padding: '0.4rem 0.6rem' }}>Step</th>
                      <th style={{ padding: '0.4rem 0.6rem' }}>Status</th>
                      <th style={{ padding: '0.4rem 0.6rem' }}>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {traceData.hops?.map((h) => (
                      <tr key={h.hop} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '0.4rem 0.6rem', fontWeight: 800 }}>{h.hop}</td>
                        <td style={{ padding: '0.4rem 0.6rem', fontWeight: 600 }}>{h.name}</td>
                        <td style={{ padding: '0.4rem 0.6rem' }}>
                          <Badge variant={h.status === 'PASS' ? 'success' : h.status === 'FAIL' ? 'danger' : 'primary'}>
                            {h.status}
                          </Badge>
                        </td>
                        <td style={{ padding: '0.4rem 0.6rem', fontSize: '0.75rem', color: 'var(--ink)' }}>{h.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {traceData.riders_feed_breakdown?.length > 0 && (
                <div>
                  <h4 style={{ fontSize: '0.82rem', fontWeight: 800, margin: '0.5rem 0 0.25rem 0' }}>Rider Feed Breakdown:</h4>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                    {traceData.riders_feed_breakdown.map((rb, idx) => (
                      <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.75rem', padding: '0.3rem 0.5rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)' }}>
                        <span style={{ fontWeight: 700 }}>{rb.rider}</span>
                        <Badge variant={rb.status === 'VISIBLE' ? 'success' : 'neutral'}>{rb.status}</Badge>
                        <span style={{ color: 'var(--muted)', marginLeft: 'auto' }}>{rb.reason}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Modal>
      )}

      {/* Action Modal (Cancel / Force-Complete) */}
      {(actionType === 'cancel' || actionType === 'force-complete') && (
        <Modal
          open={true}
          onClose={() => setActionType(null)}
          title={actionType === 'cancel' ? `Cancel Order #${selectedOrder?.id}` : `Emergency Force Complete #${selectedOrder?.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--ink)' }}>
              {actionType === 'cancel'
                ? 'This action will immediately cancel the order and credit a full refund to the customer.'
                : 'This action bypasses customer OTP validation and flags the order as delivered via admin intervention.'}
            </p>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Audited Reason (Mandatory):
              </label>
              <Input
                placeholder="Explain reason for this administrative intervention..."
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setActionType(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={handleExecuteAction}
                disabled={submittingAction || !actionReason.trim()}
              >
                {submittingAction ? 'Executing...' : 'Confirm Action'}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Reassign Rider Modal with Nearby Active Riders Explorer */}
      {actionType === 'reassign' && (
        <Modal
          open={true}
          onClose={() => setActionType(null)}
          title={`Reassign Rider for Order #${selectedOrder?.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', maxHeight: '70vh', overflowY: 'auto' }}>
            {/* Radius & Around Controls */}
            <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap', padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
              <div style={{ flex: 1, minWidth: 140 }}>
                <span style={{ fontSize: '0.75rem', fontWeight: 700 }}>Search Radius: {radius} km</span>
                <input
                  type="range"
                  min="1"
                  max="10"
                  value={radius}
                  onChange={(e) => {
                    const r = Number(e.target.value);
                    setRadius(r);
                    fetchNearbyRiders(selectedOrder.id, r, around);
                  }}
                  style={{ width: '100%', marginTop: '0.2rem' }}
                />
              </div>

              <div style={{ display: 'flex', gap: '0.3rem' }}>
                {['restaurant', 'customer', 'both'].map((ar) => (
                  <button
                    key={ar}
                    type="button"
                    onClick={() => {
                      setAround(ar);
                      fetchNearbyRiders(selectedOrder.id, radius, ar);
                    }}
                    style={{
                      padding: '0.35rem 0.65rem',
                      borderRadius: 'var(--radius-sm)',
                      border: 'none',
                      backgroundColor: around === ar ? 'var(--primary)' : 'var(--surface)',
                      color: around === ar ? '#fff' : 'var(--ink)',
                      fontSize: '0.72rem',
                      fontWeight: 700,
                      cursor: 'pointer',
                    }}
                  >
                    Around {ar}
                  </button>
                ))}
              </div>
            </div>

            {/* Nearby Active Riders List */}
            <div>
              <div style={{ fontSize: '0.8rem', fontWeight: 800, color: 'var(--muted)', marginBottom: '0.4rem', textTransform: 'uppercase' }}>
                Nearby Active Riders ({nearbyRiders.length}):
              </div>

              {loadingNearby ? (
                <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>
                  Scanning online riders with fresh heartbeat...
                </div>
              ) : nearbyRiders.length === 0 ? (
                <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
                  No active approved riders found within {radius} km. Try expanding the radius slider above.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  {nearbyRiders.map((r) => {
                    const isSelected = selectedRiderId === r.id;
                    const phoneDisplay = revealedPhones[r.id] || r.phone;

                    return (
                      <div
                        key={r.id}
                        onClick={() => setSelectedRiderId(r.id)}
                        style={{
                          padding: '0.75rem',
                          borderRadius: 'var(--radius-md)',
                          border: `2px solid ${isSelected ? 'var(--primary)' : 'var(--border)'}`,
                          backgroundColor: isSelected ? 'rgba(255, 107, 53, 0.05)' : 'var(--surface)',
                          cursor: 'pointer',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: '0.5rem',
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 700, fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                            <span>{r.full_name || r.username}</span>
                            <span style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 500 }}>
                              ({r.vehicle_type})
                            </span>
                          </div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', display: 'flex', gap: '0.75rem', marginTop: '0.2rem' }}>
                            <span>📍 {r.distance_km} km away</span>
                            <span>⏱️ ETA ~{r.eta_minutes} min</span>
                            <span>📦 Active: {r.active_orders_count}/3</span>
                            <span>Seen: {r.last_seen_seconds_ago}s ago</span>
                          </div>
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          <span style={{ fontSize: '0.75rem', fontWeight: 600 }}>{phoneDisplay}</span>
                          {!revealedPhones[r.id] && (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleRevealPhone(r.id);
                              }}
                              title="Reveal unmasked phone (audited)"
                              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--primary)', padding: '0.2rem' }}
                            >
                              <Eye size={14} />
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Reason Input */}
            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Reassignment Reason (Mandatory):
              </label>
              <Input
                placeholder="e.g. Previous rider delayed / motorcycle issue..."
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
              />
            </div>

            {/* Modal Actions */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setActionType(null)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleExecuteAction}
                disabled={submittingAction || !selectedRiderId || !actionReason.trim()}
              >
                {submittingAction ? 'Reassigning...' : 'Confirm Reassignment'}
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
