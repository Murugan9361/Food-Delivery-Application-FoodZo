import React, { useState, useEffect } from 'react';
import {
  ShoppingBag, Search, Filter, RefreshCw, UserCheck, AlertTriangle,
  X, Check, Clock, MapPin, Bike, Phone, Eye, ShieldAlert, ArrowRight,
  Bell, Mail, Smartphone, Send, FileText, CheckCircle2, ChevronRight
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

  // Order Details / Timeline Modal
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [orderDetails, setOrderDetails] = useState(null);
  const [orderTimeline, setOrderTimeline] = useState([]);
  const [orderNotifications, setOrderNotifications] = useState({ sms_logs: [], email_logs: [] });
  const [addressIssues, setAddressIssues] = useState([]);
  const [resolvingIssueId, setResolvingIssueId] = useState(null);

  // Trace Flow State
  const [traceModalOpen, setTraceModalOpen] = useState(false);
  const [traceLoading, setTraceLoading] = useState(false);
  const [traceData, setTraceData] = useState(null);

  // Receipt Modal State
  const [receiptModalOpen, setReceiptModalOpen] = useState(false);
  const [receiptData, setReceiptData] = useState(null);

  // Actions State
  const [actionType, setActionType] = useState(null); // 'cancel' | 'force-complete' | 'force-status' | 'reassign'
  const [targetStatus, setTargetStatus] = useState('');
  const [actionReason, setActionReason] = useState('');
  const [submittingAction, setSubmittingAction] = useState(false);

  // Reassignment & Nearby Riders State
  const [nearbyRiders, setNearbyRiders] = useState([]);
  const [loadingNearby, setLoadingNearby] = useState(false);
  const [radius, setRadius] = useState(5);
  const [around, setAround] = useState('restaurant'); // 'restaurant' | 'customer' | 'both'
  const [includeAllRiders, setIncludeAllRiders] = useState(false);
  const [selectedRiderId, setSelectedRiderId] = useState(null);
  const [revealedPhones, setRevealedPhones] = useState({});

  // Phone Reveal Dialog State
  const [phoneRevealRider, setPhoneRevealRider] = useState(null);
  const [phoneRevealReason, setPhoneRevealReason] = useState('');
  const [revealingPhone, setRevealingPhone] = useState(false);

  // Dispatch Action Loading
  const [dispatchingOrderId, setDispatchingOrderId] = useState(null);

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

  const openOrderDetails = async (order) => {
    setSelectedOrder(order);
    setActionType(null);
    try {
      const res = await api.get(`superadmin/orders/${order.id}/`);
      setOrderDetails(res.data);
      setOrderTimeline(res.data.timeline || res.data.events || []);
    } catch {
      setOrderDetails(null);
      setOrderTimeline([]);
    }

    try {
      const notifRes = await api.get(`superadmin/orders/${order.id}/notifications/`);
      setOrderNotifications(notifRes.data || { sms_logs: [], email_logs: [] });
    } catch {
      setOrderNotifications({ sms_logs: [], email_logs: [] });
    }

    try {
      const issueRes = await api.get(`superadmin/orders/${order.id}/address-issues/`);
      setAddressIssues(issueRes.data || []);
    } catch {
      setAddressIssues([]);
    }
  };

  const handleResolveAddressIssue = async (issueId) => {
    const reason = window.prompt('Enter reason for resolving this address issue:');
    if (!reason || !reason.trim()) return;
    setResolvingIssueId(issueId);
    try {
      await api.patch(`superadmin/address-issues/${issueId}/resolve/`, { reason: reason.trim() });
      toast.success('Address issue resolved.');
      if (selectedOrder?.id) {
        const issueRes = await api.get(`superadmin/orders/${selectedOrder.id}/address-issues/`);
        setAddressIssues(issueRes.data || []);
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to resolve address issue.');
    } finally {
      setResolvingIssueId(null);
    }
  };

  const openReceiptModal = async (order) => {
    setSelectedOrder(order);
    setReceiptModalOpen(true);
    try {
      const res = await api.get(`superadmin/orders/${order.id}/`);
      setReceiptData(res.data);
    } catch {
      setReceiptData(null);
      toast.error('Failed to load order receipt details.');
    }
  };

  const openReassignModal = (order) => {
    setSelectedOrder(order);
    setSelectedRiderId(null);
    setActionType('reassign');
    setActionReason('');
    setIncludeAllRiders(false);
    fetchNearbyRiders(order.id, radius, around, false);
  };

  const fetchNearbyRiders = async (orderId, rad, arnd, all = includeAllRiders) => {
    setLoadingNearby(true);
    try {
      const res = await api.get(`superadmin/orders/${orderId}/nearby-riders/`, {
        params: { radius: rad, around: arnd, include_all: all ? 'true' : 'false' }
      });
      setNearbyRiders(res.data.riders || []);
    } catch {
      setNearbyRiders([]);
      toast.error('Failed to query nearby active riders.');
    } finally {
      setLoadingNearby(false);
    }
  };

  const handleDispatch = async (order) => {
    setDispatchingOrderId(order.id);
    try {
      const res = await api.post(`superadmin/orders/${order.id}/dispatch/`, {
        reason: 'Superadmin triggered broadcast dispatch to active riders'
      });
      const offersCount = res.data.offers_created || 0;
      toast.success(
        offersCount > 0
          ? `Dispatched Order #${order.id}! Sent offers to ${offersCount} nearby rider(s).`
          : `Dispatch broadcast sent for Order #${order.id}. Current status: ${res.data.status || 'Active'}`
      );
      fetchOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Dispatch broadcast failed.');
    } finally {
      setDispatchingOrderId(null);
    }
  };

  const handleConfirmRevealPhone = async () => {
    if (!phoneRevealRider || !phoneRevealReason.trim()) {
      toast.error('Audited reason is required to unmask rider phone.');
      return;
    }
    setRevealingPhone(true);
    try {
      const res = await api.post(`superadmin/riders/${phoneRevealRider.id}/reveal-phone/`, {
        reason: phoneRevealReason.trim()
      });
      setRevealedPhones((prev) => ({ ...prev, [phoneRevealRider.id]: res.data.phone }));
      toast.success(`Unmasked phone for ${phoneRevealRider.username}: ${res.data.phone}`);
      setPhoneRevealRider(null);
      setPhoneRevealReason('');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reveal phone.');
    } finally {
      setRevealingPhone(false);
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
      } else if (actionType === 'force-status') {
        if (!targetStatus) {
          toast.error('Please select a target status.');
          setSubmittingAction(false);
          return;
        }
        await api.post(`superadmin/orders/${selectedOrder.id}/force-status/`, {
          status: targetStatus,
          reason: actionReason.trim()
        });
        toast.success(`Order #${selectedOrder.id} status updated to ${targetStatus}.`);
      }

      setActionType(null);
      setSelectedOrder(null);
      setTraceModalOpen(false);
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
      (o.restaurant || o.restaurant_name || '').toLowerCase().includes(search.toLowerCase()) ||
      (o.rider || o.delivery_partner?.username || '').toLowerCase().includes(search.toLowerCase());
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
          {loading ? 'Refreshing...' : 'Refresh'}
        </Button>
      </div>

      {/* Filter Bar */}
      <Card style={{ padding: '0.85rem 1rem', display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <div style={{ flex: 1, minWidth: 200, position: 'relative' }}>
          <Input
            data-testid="sa-orders-search"
            aria-label="Search orders"
            placeholder="Search order ID, customer, restaurant, rider..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div style={{ display: 'flex', gap: '0.35rem', overflowX: 'auto' }}>
          {['ALL', 'PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'].map((st) => {
            const count = st === 'ALL' ? orders.length : orders.filter((o) => o.status === st).length;
            const isSelected = statusFilter === st;
            return (
              <button
                key={st}
                onClick={() => setStatusFilter(st)}
                style={{
                  padding: '0.4rem 0.75rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: isSelected ? 'var(--primary)' : 'var(--bg)',
                  color: isSelected ? '#fff' : 'var(--ink)',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.35rem',
                  transition: 'background-color 0.15s ease',
                }}
              >
                <span>{st}</span>
                <span
                  style={{
                    backgroundColor: isSelected ? 'rgba(255,255,255,0.25)' : 'var(--border)',
                    padding: '1px 5px',
                    borderRadius: '10px',
                    fontSize: '0.68rem',
                  }}
                >
                  {count}
                </span>
              </button>
            );
          })}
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
                filteredOrders.map((o) => {
                  const isActive = o.status !== 'DELIVERED' && o.status !== 'CANCELLED';
                  const hasRider = Boolean(o.rider || o.delivery_partner?.username);

                  return (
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
                        {hasRider ? (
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
                        <div style={{ display: 'inline-flex', gap: '0.35rem', flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                          {/* Trace Button */}
                          <Button
                            variant="outline"
                            size="sm"
                            data-testid="sa-orders-trace"
                            aria-label="Inspect Flow Trace"
                            onClick={() => openOrderTrace(o)}
                            title="Inspect 10-hop delivery trace"
                          >
                            Trace
                          </Button>

                          {/* Timeline Button */}
                          <Button
                            variant="outline"
                            size="sm"
                            data-testid="sa-orders-timeline"
                            aria-label="Open Order Timeline Modal"
                            onClick={() => openOrderDetails(o)}
                            title="View events and notification logs"
                          >
                            Timeline
                          </Button>

                          {isActive && (
                            <>
                              {/* Dispatch Button (for unassigned or waiting orders) */}
                              {!hasRider && (
                                <Button
                                  variant="outline"
                                  size="sm"
                                  icon={<Send size={12} />}
                                  onClick={() => handleDispatch(o)}
                                  disabled={dispatchingOrderId === o.id}
                                  title="Broadcast order wave to nearby riders"
                                >
                                  {dispatchingOrderId === o.id ? 'Sending...' : 'Dispatch'}
                                </Button>
                              )}

                              {/* Reassign / Assign Button */}
                              <Button
                                variant="outline"
                                size="sm"
                                data-testid="sa-orders-reassign"
                                aria-label="Reassign Order Rider"
                                icon={<Bike size={12} />}
                                onClick={() => openReassignModal(o)}
                                title={hasRider ? 'Reassign order to a different rider' : 'Assign an active approved rider'}
                              >
                                {hasRider ? 'Reassign' : 'Assign'}
                              </Button>

                              {/* Change Status Button */}
                              <Button
                                variant="outline"
                                size="sm"
                                data-testid="sa-orders-force-complete"
                                aria-label="Advance or Force Complete Order"
                                onClick={() => {
                                  setSelectedOrder(o);
                                  setActionType('force-status');
                                  setActionReason('');
                                  setTargetStatus(
                                    o.status === 'PLACED' ? 'ACCEPTED' :
                                    o.status === 'ACCEPTED' ? 'PREPARING' :
                                    o.status === 'PREPARING' ? 'READY' :
                                    o.status === 'READY' ? 'OUT_FOR_DELIVERY' : 'DELIVERED'
                                  );
                                }}
                                title="Advance order status"
                              >
                                Advance
                              </Button>

                              {/* Cancel Button */}
                              <Button
                                variant="danger"
                                size="sm"
                                data-testid="sa-orders-cancel"
                                aria-label="Force Cancel Order"
                                onClick={() => {
                                  setSelectedOrder(o);
                                  setActionType('cancel');
                                  setActionReason('');
                                }}
                                title="Cancel order and refund customer wallet"
                              >
                                Cancel
                              </Button>
                            </>
                          )}

                          {!isActive && (
                            /* Receipt / Invoice Button for Delivered & Cancelled */
                            <Button
                              variant="outline"
                              size="sm"
                              icon={<FileText size={12} />}
                              onClick={() => openReceiptModal(o)}
                              title="View itemized receipt and invoice details"
                            >
                              Receipt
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

      {/* Order Details / Timeline Modal */}
      {selectedOrder && actionType === null && (
        <Modal open={true} onClose={() => setSelectedOrder(null)} title={`Order #${selectedOrder.id} Inspection`}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', maxHeight: '75vh', overflowY: 'auto' }}>
            {/* Overview Summary */}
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
                <div style={{ fontWeight: 700 }}>
                  <Badge variant={selectedOrder.status === 'DELIVERED' ? 'success' : selectedOrder.status === 'CANCELLED' ? 'danger' : 'primary'}>
                    {selectedOrder.status}
                  </Badge>
                </div>
              </div>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Total Amount:</span>
                <div style={{ fontWeight: 700 }}>₹{selectedOrder.total}</div>
              </div>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Assigned Rider:</span>
                <div style={{ fontWeight: 700 }}>
                  {selectedOrder.rider || selectedOrder.delivery_partner?.username || 'Unassigned'}
                </div>
              </div>
              <div>
                <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Delivery Address:</span>
                <div style={{ fontWeight: 600, fontSize: '0.78rem' }}>{orderDetails?.delivery_address || 'Customer Location'}</div>
              </div>
            </div>

            {/* Order Items Breakdown */}
            {orderDetails?.items && orderDetails.items.length > 0 && (
              <div>
                <h4 style={{ fontSize: '0.85rem', fontWeight: 800, margin: '0 0 0.5rem 0' }}>Order Items:</h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                  {orderDetails.items.map((it) => (
                    <div key={it.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0.6rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem' }}>
                      <span>{it.quantity}x {it.name} {it.variant_name ? `(${it.variant_name})` : ''}</span>
                      <span style={{ fontWeight: 700 }}>₹{it.price}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Status Timeline */}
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

            {/* Address Issues Tab / Section (Part B) */}
            <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: '0.5rem' }}>
                <MapPin size={14} color="var(--warning)" />
                <h4 style={{ fontSize: '0.85rem', fontWeight: 800, margin: 0 }}>Rider Address Difficulties:</h4>
              </div>

              {addressIssues.length === 0 ? (
                <p style={{ color: 'var(--muted)', fontSize: '0.8rem', margin: 0 }}>No address difficulties reported.</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  {addressIssues.map((iss) => (
                    <div
                      key={iss.id}
                      style={{
                        padding: '0.5rem 0.75rem',
                        backgroundColor: 'var(--bg)',
                        borderRadius: 'var(--radius-sm)',
                        border: '1px solid var(--border)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 4,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span style={{ fontWeight: 700, fontSize: '0.8rem', color: 'var(--danger)' }}>
                          ⚠️ {iss.type}: {iss.rider_username}
                        </span>
                        <span
                          style={{
                            fontSize: '0.7rem',
                            fontWeight: 800,
                            padding: '1px 6px',
                            borderRadius: 4,
                            backgroundColor: iss.status === 'ADMIN_RESOLVED' ? 'rgba(27,166,114,0.15)' :
                                             iss.status === 'CUSTOMER_RESPONDED' ? 'rgba(37,99,235,0.15)' : 'rgba(225,29,72,0.15)',
                            color: iss.status === 'ADMIN_RESOLVED' ? 'var(--success)' :
                                   iss.status === 'CUSTOMER_RESPONDED' ? '#2563EB' : 'var(--danger)',
                          }}
                        >
                          {iss.status}
                        </span>
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--ink)' }}>
                        {iss.note}
                      </div>
                      {iss.corrected_lat && iss.corrected_lng && (
                        <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
                          Corrected pin suggested: {iss.corrected_lat}, {iss.corrected_lng}
                        </div>
                      )}
                      {iss.status !== 'ADMIN_RESOLVED' && (
                        <div style={{ marginTop: 4 }}>
                          <Button
                            variant="outline"
                            size="sm"
                            data-testid="sa-orders-resolve-address-issue"
                            aria-label="Resolve Rider Address Difficulty"
                            loading={resolvingIssueId === iss.id}
                            onClick={() => handleResolveAddressIssue(iss.id)}
                            style={{ fontSize: '0.72rem', padding: '2px 8px' }}
                          >
                            Mark Resolved
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Action Bar inside Timeline Modal */}
            <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <Button
                  variant="outline"
                  size="sm"
                  style={{ flex: 1 }}
                  onClick={() => openOrderTrace(selectedOrder)}
                >
                  Inspect Flow Trace (H1..H10)
                </Button>

                {selectedOrder.status !== 'DELIVERED' && selectedOrder.status !== 'CANCELLED' && (
                  <>
                    <Button
                      variant="outline"
                      size="sm"
                      icon={<Bike size={13} />}
                      onClick={() => openReassignModal(selectedOrder)}
                    >
                      Assign Rider
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      icon={<Send size={13} />}
                      onClick={() => handleDispatch(selectedOrder)}
                    >
                      Dispatch
                    </Button>
                  </>
                )}
              </div>

              {selectedOrder.status === 'OUT_FOR_DELIVERY' && (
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
              )}

              <Button variant="outline" size="sm" onClick={() => setSelectedOrder(null)} style={{ alignSelf: 'flex-end', marginTop: '0.25rem' }}>
                Close
              </Button>
            </div>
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
            <div style={{ textAlign: 'center', padding: '2rem' }}>Loading trace diagnostics...</div>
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

              {/* Action Bar inside Trace Modal */}
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  {selectedOrder.status !== 'DELIVERED' && selectedOrder.status !== 'CANCELLED' && (
                    <>
                      <Button
                        variant="outline"
                        size="sm"
                        icon={<Send size={12} />}
                        onClick={() => handleDispatch(selectedOrder)}
                      >
                        Dispatch Wave
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        icon={<Bike size={12} />}
                        onClick={() => {
                          setTraceModalOpen(false);
                          openReassignModal(selectedOrder);
                        }}
                      >
                        Reassign Rider
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        onClick={() => {
                          setTraceModalOpen(false);
                          setActionType('cancel');
                          setActionReason('');
                        }}
                      >
                        Cancel Order
                      </Button>
                    </>
                  )}
                </div>

                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setTraceModalOpen(false);
                    setTraceData(null);
                  }}
                >
                  Close
                </Button>
              </div>
            </div>
          )}
        </Modal>
      )}

      {/* Itemized Receipt / Invoice Modal */}
      {receiptModalOpen && selectedOrder && (
        <Modal
          open={true}
          onClose={() => {
            setReceiptModalOpen(false);
            setReceiptData(null);
          }}
          title={`Order #${selectedOrder.id} Receipt & Summary`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', maxHeight: '75vh', overflowY: 'auto' }}>
            {/* Header / Bill Info */}
            <div style={{ padding: '0.85rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                <span style={{ fontSize: '1rem', fontWeight: 800 }}>FoodZo Tax Invoice</span>
                <Badge variant={selectedOrder.status === 'DELIVERED' ? 'success' : selectedOrder.status === 'CANCELLED' ? 'danger' : 'primary'}>
                  {selectedOrder.status}
                </Badge>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.4rem', fontSize: '0.78rem' }}>
                <div><span style={{ color: 'var(--muted)' }}>Restaurant:</span> <strong>{selectedOrder.restaurant || selectedOrder.restaurant_name}</strong></div>
                <div><span style={{ color: 'var(--muted)' }}>Customer:</span> <strong>{selectedOrder.customer || selectedOrder.user?.username}</strong></div>
                <div><span style={{ color: 'var(--muted)' }}>Delivery Partner:</span> <strong>{selectedOrder.rider || selectedOrder.delivery_partner?.username || 'Unassigned'}</strong></div>
                <div><span style={{ color: 'var(--muted)' }}>Placed At:</span> <strong>{new Date(selectedOrder.created_at || Date.now()).toLocaleString()}</strong></div>
              </div>
            </div>

            {/* Items Table */}
            <div>
              <h4 style={{ fontSize: '0.82rem', fontWeight: 800, margin: '0 0 0.4rem 0', textTransform: 'uppercase', color: 'var(--muted)' }}>
                Ordered Items
              </h4>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {receiptData?.items?.map((it) => (
                  <div key={it.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.45rem 0.6rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-sm)', fontSize: '0.82rem' }}>
                    <div>
                      <span style={{ fontWeight: 700 }}>{it.quantity}x {it.name}</span>
                      {it.variant_name && <span style={{ color: 'var(--muted)', fontSize: '0.75rem', marginLeft: 4 }}>({it.variant_name})</span>}
                    </div>
                    <span style={{ fontWeight: 700 }}>₹{it.price}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Price Breakdown */}
            {receiptData?.bill && (
              <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.6rem', display: 'flex', flexDirection: 'column', gap: '0.3rem', fontSize: '0.82rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--muted)' }}>Item Subtotal:</span>
                  <span>₹{receiptData.bill.subtotal}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--muted)' }}>Delivery Fee:</span>
                  <span>₹{receiptData.bill.delivery_fee}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--muted)' }}>Taxes & GST:</span>
                  <span>₹{receiptData.bill.tax}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ color: 'var(--muted)' }}>Platform Fee:</span>
                  <span>₹{receiptData.bill.platform_fee}</span>
                </div>
                {Number(receiptData.bill.discount) > 0 && (
                  <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)' }}>
                    <span>Coupon Discount:</span>
                    <span>-₹{receiptData.bill.discount}</span>
                  </div>
                )}
                <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 800, fontSize: '0.95rem', borderTop: '1px dashed var(--border)', paddingTop: '0.4rem', marginTop: '0.2rem' }}>
                  <span>Grand Total:</span>
                  <span style={{ color: 'var(--primary)' }}>₹{receiptData.bill.total || selectedOrder.total}</span>
                </div>
              </div>
            )}

            {/* Modal Actions */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setReceiptModalOpen(false);
                  setReceiptData(null);
                }}
              >
                Close Receipt
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Advance Status Modal */}
      {actionType === 'force-status' && selectedOrder && (
        <Modal
          open={true}
          onClose={() => setActionType(null)}
          title={`Advance Status for Order #${selectedOrder.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--ink)' }}>
              Current status: <strong>{selectedOrder.status}</strong>. Select the target forward status to advance:
            </p>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Target Forward Status:
              </label>
              <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                {['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED'].map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => setTargetStatus(st)}
                    style={{
                      padding: '0.35rem 0.65rem',
                      borderRadius: 'var(--radius-sm)',
                      border: 'none',
                      backgroundColor: targetStatus === st ? 'var(--primary)' : 'var(--bg)',
                      color: targetStatus === st ? '#fff' : 'var(--ink)',
                      fontSize: '0.75rem',
                      fontWeight: 700,
                      cursor: 'pointer',
                    }}
                  >
                    {st}
                  </button>
                ))}
              </div>
            </div>

            {/* Quick Reason Suggestions */}
            <div>
              <label style={{ fontSize: '0.75rem', color: 'var(--muted)', display: 'block', marginBottom: '0.25rem' }}>
                Quick Reasons:
              </label>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {[
                  'Kitchen confirmed preparation complete',
                  'Admin dispatch override',
                  'Customer requested immediate advance',
                  'Emergency delivery completion'
                ].map((reason) => (
                  <button
                    key={reason}
                    type="button"
                    onClick={() => setActionReason(reason)}
                    style={{
                      padding: '0.25rem 0.5rem',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      backgroundColor: actionReason === reason ? 'rgba(255,107,53,0.1)' : 'var(--surface)',
                      color: 'var(--ink)',
                      fontSize: '0.72rem',
                      cursor: 'pointer',
                    }}
                  >
                    {reason}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Audited Reason (Mandatory):
              </label>
              <Input
                placeholder="Explain reason for this administrative status override..."
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem', marginTop: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setActionType(null)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleExecuteAction}
                disabled={submittingAction || !targetStatus || !actionReason.trim()}
              >
                {submittingAction ? 'Applying...' : 'Confirm Status Change'}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Action Modal (Cancel / Force-Complete) */}
      {(actionType === 'cancel' || actionType === 'force-complete') && selectedOrder && (
        <Modal
          open={true}
          onClose={() => setActionType(null)}
          title={actionType === 'cancel' ? `Cancel Order #${selectedOrder.id}` : `Emergency Force Complete #${selectedOrder.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--ink)' }}>
              {actionType === 'cancel'
                ? `This action will immediately cancel Order #${selectedOrder.id} and credit a full refund of ₹${selectedOrder.total} to the customer's wallet.`
                : 'This action bypasses customer OTP validation and flags the order as delivered via admin intervention.'}
            </p>

            {/* Quick Reason Suggestions */}
            <div>
              <label style={{ fontSize: '0.75rem', color: 'var(--muted)', display: 'block', marginBottom: '0.25rem' }}>
                Quick Reasons:
              </label>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {(actionType === 'cancel'
                  ? [
                      'Customer requested cancellation',
                      'Restaurant unable to fulfill',
                      'No available delivery partner',
                      'Duplicate order placed in error'
                    ]
                  : [
                      'Customer verified receipt in person (phone unavailable)',
                      'Customer unable to receive OTP',
                      'Rider confirmed handoff with diner',
                      'System recovery override'
                    ]
                ).map((reason) => (
                  <button
                    key={reason}
                    type="button"
                    onClick={() => setActionReason(reason)}
                    style={{
                      padding: '0.25rem 0.5rem',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      backgroundColor: actionReason === reason ? 'rgba(255,107,53,0.1)' : 'var(--surface)',
                      color: 'var(--ink)',
                      fontSize: '0.72rem',
                      cursor: 'pointer',
                    }}
                  >
                    {reason}
                  </button>
                ))}
              </div>
            </div>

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
                Back
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={handleExecuteAction}
                disabled={submittingAction || !actionReason.trim()}
              >
                {submittingAction ? 'Processing...' : (actionType === 'cancel' ? 'Confirm Cancellation & Refund' : 'Confirm Delivery Override')}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Reassign Rider Modal with Nearby Active Riders Explorer */}
      {actionType === 'reassign' && selectedOrder && (
        <Modal
          open={true}
          onClose={() => setActionType(null)}
          title={`Assign Rider for Order #${selectedOrder.id}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', maxHeight: '70vh', overflowY: 'auto' }}>
            {/* Radius & Around Controls */}
            <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap', padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
              <div style={{ flex: 1, minWidth: 140 }}>
                <span style={{ fontSize: '0.75rem', fontWeight: 700 }}>Search Radius: {radius} km</span>
                <input
                  type="range"
                  min="1"
                  max="20"
                  value={radius}
                  onChange={(e) => {
                    const r = Number(e.target.value);
                    setRadius(r);
                    fetchNearbyRiders(selectedOrder.id, r, around, includeAllRiders);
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
                      fetchNearbyRiders(selectedOrder.id, radius, ar, includeAllRiders);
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

              {/* Toggle to show all approved online riders */}
              <button
                type="button"
                onClick={() => {
                  const nextVal = !includeAllRiders;
                  setIncludeAllRiders(nextVal);
                  fetchNearbyRiders(selectedOrder.id, radius, around, nextVal);
                }}
                style={{
                  padding: '0.35rem 0.65rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: includeAllRiders ? 'var(--primary)' : 'var(--surface)',
                  color: includeAllRiders ? '#fff' : 'var(--ink)',
                  fontSize: '0.72rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                }}
              >
                {includeAllRiders ? '✓ Showing All Online Riders' : 'Show All Online Riders'}
              </button>
            </div>

            {/* Nearby Active Riders List */}
            <div>
              <div style={{ fontSize: '0.8rem', fontWeight: 800, color: 'var(--muted)', marginBottom: '0.4rem', textTransform: 'uppercase', display: 'flex', justifyContent: 'space-between' }}>
                <span>Available Riders ({nearbyRiders.length}):</span>
                {loadingNearby && <span style={{ color: 'var(--primary)' }}>Scanning...</span>}
              </div>

              {loadingNearby ? (
                <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>
                  Scanning online riders...
                </div>
              ) : nearbyRiders.length === 0 ? (
                <div style={{ padding: '1.5rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
                  No active approved riders found within {radius} km. Try clicking "Show All Online Riders" above or expanding the radius.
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
                            {isSelected && (
                              <CheckCircle2 size={16} color="var(--primary)" />
                            )}
                          </div>
                          <div style={{ fontSize: '0.75rem', color: 'var(--muted)', display: 'flex', gap: '0.75rem', marginTop: '0.2rem', flexWrap: 'wrap' }}>
                            <span>📍 {r.distance_km} km away</span>
                            <span>⏱️ ETA ~{r.eta_minutes} min</span>
                            <span>📦 Active: {r.active_orders_count}/3</span>
                            <span>Seen: {r.last_seen_seconds_ago}s ago</span>
                          </div>
                        </div>

                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          <span style={{ fontSize: '0.75rem', fontWeight: 600, fontFamily: 'monospace' }}>{phoneDisplay}</span>
                          {!revealedPhones[r.id] && (
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setPhoneRevealRider(r);
                                setPhoneRevealReason('');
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

            {/* Quick Reason Suggestions */}
            <div>
              <label style={{ fontSize: '0.75rem', color: 'var(--muted)', display: 'block', marginBottom: '0.25rem' }}>
                Quick Reasons:
              </label>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {[
                  'Previous rider delayed / motorcycle breakdown',
                  'Administrative priority dispatch',
                  'Customer requested specific rider',
                  'Manual order reassignment by ops'
                ].map((reason) => (
                  <button
                    key={reason}
                    type="button"
                    onClick={() => setActionReason(reason)}
                    style={{
                      padding: '0.25rem 0.5rem',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      backgroundColor: actionReason === reason ? 'rgba(255,107,53,0.1)' : 'var(--surface)',
                      color: 'var(--ink)',
                      fontSize: '0.72rem',
                      cursor: 'pointer',
                    }}
                  >
                    {reason}
                  </button>
                ))}
              </div>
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
                {submittingAction ? 'Assigning...' : 'Confirm Assignment'}
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Phone Reveal Dialog Modal */}
      {phoneRevealRider && (
        <Modal
          open={true}
          onClose={() => setPhoneRevealRider(null)}
          title={`Unmask Phone for Rider ${phoneRevealRider.username}`}
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--ink)' }}>
              Administrative privacy policy requires a documented, audited reason to unmask this rider partner's contact phone number.
            </p>

            <div>
              <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
                Audited Reason (Mandatory):
              </label>
              <Input
                placeholder="e.g. Contacting rider regarding order delay or breakdown..."
                value={phoneRevealReason}
                onChange={(e) => setPhoneRevealReason(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <Button variant="outline" size="sm" onClick={() => setPhoneRevealRider(null)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleConfirmRevealPhone}
                disabled={revealingPhone || !phoneRevealReason.trim()}
              >
                {revealingPhone ? 'Unmasking...' : 'Reveal Phone Number'}
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
