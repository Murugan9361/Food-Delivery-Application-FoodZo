import React, { useState, useEffect, useRef } from 'react';
import {
  DollarSign, ShoppingBag, Star, Clock, AlertCircle,
  CheckCircle, XCircle, ChefHat, Bike, Volume2, RefreshCw
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

function playChime() {
  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    const ctx = new AudioContext();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = 'sine';
    osc.frequency.setValueAtTime(587.33, ctx.currentTime); // D5
    osc.frequency.setValueAtTime(880, ctx.currentTime + 0.12); // A5

    gain.gain.setValueAtTime(0.3, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.6);

    osc.connect(gain);
    gain.connect(ctx.destination);

    osc.start();
    osc.stop(ctx.currentTime + 0.6);
  } catch {}
}

export default function OwnerOverview() {
  const [orders, setOrders] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState(null);

  // Modals
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [acceptPrepTime, setAcceptPrepTime] = useState(20);
  const [rejectReason, setRejectReason] = useState('');
  const [actionModal, setActionModal] = useState(null); // 'accept' | 'reject'

  const lastOrderCountRef = useRef(0);

  const fetchOrders = async (initial = false) => {
    try {
      const res = await api.get('owner/orders/');
      const newOrders = res.data;

      // Check for incoming placed orders to ring chime
      const placedCount = newOrders.filter((o) => o.status === 'PLACED').length;
      if (!initial && placedCount > lastOrderCountRef.current) {
        playChime();
        toast('🔔 New Order Received!', { icon: '🍽️', duration: 4000 });
      }
      lastOrderCountRef.current = placedCount;

      setOrders(newOrders);
      setLastUpdated(new Date().toLocaleTimeString());
    } catch {
    } finally {
      if (initial) setLoading(false);
    }
  };

  const fetchAnalytics = async () => {
    try {
      const res = await api.get('owner/analytics/?days=1');
      setAnalytics(res.data);
    } catch {}
  };

  useEffect(() => {
    fetchOrders(true);
    fetchAnalytics();

    // 5-second live polling
    const interval = setInterval(() => {
      fetchOrders(false);
    }, 5000);

    return () => clearInterval(interval);
  }, []);

  const handleAcceptOrder = async () => {
    if (!selectedOrder) return;
    try {
      await api.post(`owner/orders/${selectedOrder.id}/accept/`, {
        prep_time_min: Number(acceptPrepTime),
      });
      toast.success(`Order #${selectedOrder.id} accepted! Estimated prep: ${acceptPrepTime} mins.`);
      setActionModal(null);
      fetchOrders(false);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to accept order');
    }
  };

  const handleRejectOrder = async () => {
    if (!selectedOrder) return;
    try {
      await api.post(`owner/orders/${selectedOrder.id}/reject/`, {
        reason: rejectReason || 'Kitchen is currently overwhelmed with orders.',
      });
      toast.success(`Order #${selectedOrder.id} rejected.`);
      setActionModal(null);
      fetchOrders(false);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reject order');
    }
  };

  const handleStatusAdvance = async (orderId, targetStatus) => {
    try {
      if (targetStatus === 'PREPARING') {
        await api.post(`owner/orders/${orderId}/preparing/`);
        toast.success(`Order #${orderId} marked as PREPARING.`);
      } else if (targetStatus === 'READY') {
        await api.post(`owner/orders/${orderId}/ready/`);
        toast.success(`Order #${orderId} marked as READY for pickup!`);
      }
      fetchOrders(false);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update order status');
    }
  };

  // Group orders into kanban columns
  const placedOrders = orders.filter((o) => o.status === 'PLACED');
  const prepOrders = orders.filter((o) => o.status === 'ACCEPTED' || o.status === 'PREPARING');
  const readyOrders = orders.filter((o) => o.status === 'READY');
  const transitOrders = orders.filter((o) => o.status === 'OUT_FOR_DELIVERY');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Top KPI Metrics Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
          gap: '1rem',
        }}
      >
        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>TODAY'S REVENUE</span>
            <div style={{ width: 36, height: 36, borderRadius: '50%', backgroundColor: 'rgba(27, 166, 114, 0.1)', color: 'var(--success)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <DollarSign size={20} />
            </div>
          </div>
          <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.5rem', color: 'var(--ink)' }}>
            ₹{analytics?.total_revenue ? Number(analytics.total_revenue).toFixed(0) : '0'}
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            {analytics?.total_orders || 0} completed orders
          </div>
        </Card>

        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>ACTIVE ORDERS</span>
            <div style={{ width: 36, height: 36, borderRadius: '50%', backgroundColor: 'rgba(255, 107, 53, 0.1)', color: 'var(--primary)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <ShoppingBag size={20} />
            </div>
          </div>
          <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.5rem', color: 'var(--ink)' }}>
            {placedOrders.length + prepOrders.length + readyOrders.length}
          </div>
          <div style={{ fontSize: '0.78rem', color: placedOrders.length > 0 ? 'var(--danger)' : 'var(--muted)', fontWeight: placedOrders.length > 0 ? 700 : 400, marginTop: '0.25rem' }}>
            {placedOrders.length} requiring immediate acceptance
          </div>
        </Card>

        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>STORE RATING</span>
            <div style={{ width: 36, height: 36, borderRadius: '50%', backgroundColor: 'rgba(245, 179, 1, 0.1)', color: 'var(--star)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Star size={20} />
            </div>
          </div>
          <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.5rem', color: 'var(--ink)' }}>
            ★ {analytics?.avg_rating ? Number(analytics.avg_rating).toFixed(1) : '4.5'}
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Based on customer reviews
          </div>
        </Card>

        <Card style={{ padding: '1.25rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>LIVE SYNC</span>
            <div style={{ width: 36, height: 36, borderRadius: '50%', backgroundColor: 'rgba(59, 130, 246, 0.1)', color: '#3B82F6', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <RefreshCw size={18} />
            </div>
          </div>
          <div style={{ fontSize: '1.1rem', fontWeight: 700, marginTop: '0.5rem', color: 'var(--ink)' }}>
            5s Live Polling
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: '0.25rem' }}>
            Last sync: {lastUpdated || 'Connecting...'}
          </div>
        </Card>
      </div>

      {/* Kanban Order Dispatch Board */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <h3 style={{ fontSize: '1.15rem', fontWeight: 800, margin: 0 }}>
            Live Dispatch Board
          </h3>
          <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
            Orders auto-refresh every 5 seconds
          </span>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
            gap: '1rem',
            alignItems: 'start',
          }}
        >
          {/* Column 1: New Incoming Orders (PLACED) */}
          <div style={{ backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '2px solid var(--danger)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 800, fontSize: '0.9rem', color: 'var(--danger)' }}>
                <AlertCircle size={16} />
                <span>NEW ORDERS ({placedOrders.length})</span>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {placedOrders.length === 0 ? (
                <div style={{ padding: '2rem 1rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>
                  No new orders right now
                </div>
              ) : (
                placedOrders.map((o) => (
                  <div
                    key={o.id}
                    style={{
                      border: '1.5px solid var(--danger)',
                      borderRadius: 'var(--radius-md)',
                      padding: '0.85rem',
                      backgroundColor: 'rgba(229, 72, 77, 0.04)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                      <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>Order #{o.id}</span>
                      <span style={{ fontWeight: 700, color: 'var(--primary)' }}>₹{o.total}</span>
                    </div>

                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginBottom: '0.6rem' }}>
                      Customer: <strong>{o.customer_username}</strong> · {o.payment_method}
                    </div>

                    <div style={{ fontSize: '0.85rem', marginBottom: '0.75rem', lineHeight: 1.4 }}>
                      {o.items?.map((it, idx) => (
                        <div key={idx} style={{ fontWeight: 500 }}>
                          {it.quantity}x {it.menu_item_name} {it.variant_name ? `(${it.variant_name})` : ''}
                        </div>
                      ))}
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() => {
                          setSelectedOrder(o);
                          setActionModal('accept');
                        }}
                        style={{ justifyContent: 'center' }}
                      >
                        Accept
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setSelectedOrder(o);
                          setActionModal('reject');
                        }}
                        style={{ justifyContent: 'center', color: 'var(--danger)', borderColor: 'var(--danger)' }}
                      >
                        Reject
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Column 2: In Preparation (ACCEPTED / PREPARING) */}
          <div style={{ backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '2px solid var(--warning)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 800, fontSize: '0.9rem', color: 'var(--warning)' }}>
                <ChefHat size={16} />
                <span>PREPARING ({prepOrders.length})</span>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {prepOrders.length === 0 ? (
                <div style={{ padding: '2rem 1rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>
                  Kitchen is clear
                </div>
              ) : (
                prepOrders.map((o) => (
                  <div
                    key={o.id}
                    style={{
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-md)',
                      padding: '0.85rem',
                      backgroundColor: 'var(--bg)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                      <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>Order #{o.id}</span>
                      <Badge variant={o.status === 'PREPARING' ? 'primary' : 'warning'}>
                        {o.status}
                      </Badge>
                    </div>

                    <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginBottom: '0.5rem' }}>
                      Prep time: {o.prep_time_min || 20} mins · ₹{o.total}
                    </div>

                    <div style={{ fontSize: '0.85rem', marginBottom: '0.75rem', lineHeight: 1.4 }}>
                      {o.items?.map((it, idx) => (
                        <div key={idx}>
                          {it.quantity}x {it.menu_item_name}
                        </div>
                      ))}
                    </div>

                    {o.status === 'ACCEPTED' ? (
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() => handleStatusAdvance(o.id, 'PREPARING')}
                        style={{ width: '100%', justifyContent: 'center' }}
                      >
                        Start Cooking
                      </Button>
                    ) : (
                      <Button
                        size="sm"
                        variant="success"
                        onClick={() => handleStatusAdvance(o.id, 'READY')}
                        style={{ width: '100%', justifyContent: 'center' }}
                      >
                        Mark Ready for Rider
                      </Button>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Column 3: Ready for Pickup */}
          <div style={{ backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '2px solid var(--success)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 800, fontSize: '0.9rem', color: 'var(--success)' }}>
                <CheckCircle size={16} />
                <span>READY ({readyOrders.length})</span>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {readyOrders.length === 0 ? (
                <div style={{ padding: '2rem 1rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>
                  No orders waiting for pickup
                </div>
              ) : (
                readyOrders.map((o) => (
                  <div
                    key={o.id}
                    style={{
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-md)',
                      padding: '0.85rem',
                      backgroundColor: 'var(--bg)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                      <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>Order #{o.id}</span>
                      <span style={{ fontWeight: 700 }}>₹{o.total}</span>
                    </div>

                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginBottom: '0.5rem' }}>
                      {o.delivery_partner_username ? (
                        <span>Rider assigned: <strong>{o.delivery_partner_username}</strong></span>
                      ) : (
                        <span style={{ color: 'var(--warning)', fontWeight: 600 }}>Searching nearby rider...</span>
                      )}
                    </div>

                    <div style={{ fontSize: '0.82rem', color: 'var(--ink)' }}>
                      Packed & labeled. Hand over to delivery partner on arrival.
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Column 4: Out for Delivery */}
          <div style={{ backgroundColor: 'var(--surface)', borderRadius: 'var(--radius-lg)', border: '1px solid var(--border)', padding: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '2px solid #3B82F6' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 800, fontSize: '0.9rem', color: '#3B82F6' }}>
                <Bike size={16} />
                <span>WITH RIDER ({transitOrders.length})</span>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              {transitOrders.length === 0 ? (
                <div style={{ padding: '2rem 1rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.85rem' }}>
                  No orders currently in transit
                </div>
              ) : (
                transitOrders.map((o) => (
                  <div
                    key={o.id}
                    style={{
                      border: '1px solid var(--border)',
                      borderRadius: 'var(--radius-md)',
                      padding: '0.85rem',
                      backgroundColor: 'var(--bg)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                      <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>Order #{o.id}</span>
                      <span style={{ fontWeight: 700 }}>₹{o.total}</span>
                    </div>
                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
                      Rider: <strong>{o.delivery_partner_username}</strong>
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--success)', marginTop: '0.4rem', fontWeight: 600 }}>
                      En route to customer
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Accept Order Modal */}
      <Modal
        isOpen={actionModal === 'accept'}
        onClose={() => setActionModal(null)}
        title={`Accept Order #${selectedOrder?.id}`}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: 0 }}>
            Specify the estimated preparation time before the food is ready for rider pickup.
          </p>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.4rem' }}>
              Preparation Time (Minutes)
            </label>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              {[15, 20, 30, 45].map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setAcceptPrepTime(t)}
                  style={{
                    flex: 1,
                    padding: '0.5rem',
                    borderRadius: 'var(--radius-md)',
                    border: acceptPrepTime === t ? '2px solid var(--primary)' : '1px solid var(--border)',
                    backgroundColor: acceptPrepTime === t ? 'rgba(255,107,53,0.1)' : 'var(--surface)',
                    color: acceptPrepTime === t ? 'var(--primary)' : 'var(--ink)',
                    fontWeight: 700,
                    cursor: 'pointer',
                  }}
                >
                  {t}m
                </button>
              ))}
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
            <Button variant="outline" onClick={() => setActionModal(null)}>Cancel</Button>
            <Button variant="primary" onClick={handleAcceptOrder}>Confirm & Accept</Button>
          </div>
        </div>
      </Modal>

      {/* Reject Order Modal */}
      <Modal
        isOpen={actionModal === 'reject'}
        onClose={() => setActionModal(null)}
        title={`Reject Order #${selectedOrder?.id}`}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: 0 }}>
            Please select or enter the reason for rejecting this order:
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {[
              'Kitchen is currently full of orders',
              'Item ingredients are out of stock',
              'Store closing early for maintenance',
            ].map((r) => (
              <label key={r} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.88rem', cursor: 'pointer' }}>
                <input
                  type="radio"
                  name="reason"
                  checked={rejectReason === r}
                  onChange={() => setRejectReason(r)}
                />
                <span>{r}</span>
              </label>
            ))}
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
            <Button variant="outline" onClick={() => setActionModal(null)}>Back</Button>
            <Button
              variant="primary"
              style={{ backgroundColor: 'var(--danger)', borderColor: 'var(--danger)' }}
              onClick={handleRejectOrder}
            >
              Reject Order
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
