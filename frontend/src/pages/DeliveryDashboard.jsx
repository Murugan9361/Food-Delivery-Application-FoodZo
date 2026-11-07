import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Bike, Power, MapPin, Phone, CheckCircle2, TrendingUp,
  Clock, DollarSign, Award, ArrowRight, AlertCircle, Navigation
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import api from '../api';
import LiveMap from '../components/LiveMap';
import Tabs from '../components/ui/Tabs';
import Button from '../components/ui/Button';
import Toggle from '../components/ui/Toggle';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';
import Modal from '../components/ui/Modal';
import usePolling from '../hooks/usePolling';
import useLiveLocation from '../hooks/useLiveLocation';
import toast from 'react-hot-toast';

export default function DeliveryDashboard() {
  const [activeTab, setActiveTab] = useState('orders'); // 'orders' | 'earnings' | 'history'
  const [isOnline, setIsOnline] = useState(true);
  const [availableOrders, setAvailableOrders] = useState([]);
  const [myOrders, setMyOrders] = useState([]);
  const [earnings, setEarnings] = useState(null);
  const [loading, setLoading] = useState(true);

  // Status updates & Tracking Mode
  const [acceptingId, setAcceptingId] = useState(null);
  const [statusUpdating, setStatusUpdating] = useState(false);
  const [celebrationOpen, setCelebrationOpen] = useState(false);
  const [completedOrderPayout, setCompletedOrderPayout] = useState(0);

  // Manual Tracking & OTP Verification
  const [trackingMode, setTrackingMode] = useState('GPS'); // 'GPS' | 'MANUAL'
  const [otpModalOpen, setOtpModalOpen] = useState(false);
  const [enteredOtp, setEnteredOtp] = useState('');
  const [pendingOrderId, setPendingOrderId] = useState(null);

  // GPS & Live location streaming
  const { position, error: geoError } = useLiveLocation();
  const lastSentPos = useRef(null);
  const lastSentTime = useRef(0);

  // Active delivery (READY or OUT_FOR_DELIVERY)
  const activeOrder = myOrders.find((o) => ['READY', 'OUT_FOR_DELIVERY'].includes(o.status));
  const pastOrders = myOrders.filter((o) => !['READY', 'OUT_FOR_DELIVERY'].includes(o.status));

  // Fetch online status, available orders, and my deliveries
  const fetchAvailable = useCallback(async () => {
    if (!isOnline) {
      setAvailableOrders([]);
      return;
    }
    try {
      const res = await api.get('delivery/available/');
      setAvailableOrders(res.data.results || []);
    } catch {
      // ignore
    }
  }, [isOnline]);

  const fetchMyOrders = useCallback(async () => {
    try {
      const res = await api.get('delivery/my-orders/');
      setMyOrders(res.data.results || []);
    } catch {
      // ignore
    }
  }, []);

  const fetchEarnings = useCallback(async () => {
    try {
      const res = await api.get('delivery/earnings/');
      setEarnings(res.data);
    } catch {
      // ignore
    }
  }, []);

  const fetchAll = useCallback(async () => {
    await Promise.all([fetchAvailable(), fetchMyOrders(), fetchEarnings()]);
    setLoading(false);
  }, [fetchAvailable, fetchMyOrders, fetchEarnings]);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  // Polling: every 10s when idle, 5s when active delivery
  usePolling(fetchAvailable, 10000, { enabled: isOnline && !activeOrder, pauseWhenHidden: false });
  usePolling(fetchMyOrders, 5000, { enabled: Boolean(activeOrder), pauseWhenHidden: false });

  // Stream rider GPS to backend
  useEffect(() => {
    if (!position || !activeOrder) return;
    const now = Date.now();
    const timeDiff = now - lastSentTime.current;
    let distMoved = 999;
    if (lastSentPos.current) {
      const dLat = Math.abs(position.lat - lastSentPos.current.lat) * 111000;
      const dLng = Math.abs(position.lng - lastSentPos.current.lng) * 111000;
      distMoved = Math.sqrt(dLat * dLat + dLng * dLng);
    }

    if (distMoved < 15 && timeDiff < 10000) return;
    lastSentPos.current = { ...position };
    lastSentTime.current = now;

    api.post(`delivery/orders/${activeOrder.id}/location/`, { lat: position.lat, lng: position.lng })
      .catch(() => {});
  }, [position, activeOrder]);

  const handleToggleOnline = async (val) => {
    setIsOnline(val);
    try {
      const res = await api.post('delivery/online/', { is_online: val });
      setIsOnline(res.data.is_online);
      toast.success(res.data.is_online ? 'You are now Online and accepting deliveries!' : 'You are now Offline');
      if (res.data.is_online) fetchAvailable();
    } catch {
      toast.error('Could not update online status');
    }
  };

  const handleAcceptOrder = async (orderId) => {
    setAcceptingId(orderId);
    try {
      await api.post(`delivery/orders/${orderId}/accept/`);
      toast.success('Order accepted! Head to the restaurant.');
      await fetchAll();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not accept order');
    } finally {
      setAcceptingId(null);
    }
  };

  const handleUpdateStatus = async (orderId, newStatus, otp = '') => {
    // If completing delivery in manual mode or if order requires OTP
    if (newStatus === 'DELIVERED') {
      const isManual =
        trackingMode === 'MANUAL' ||
        activeOrder?.is_manual_location ||
        activeOrder?.customer_location_source === 'MANUAL';

      if (isManual && !otp) {
        setPendingOrderId(orderId);
        setOtpModalOpen(true);
        return;
      }
    }

    setStatusUpdating(true);
    try {
      const payload = { status: newStatus };
      if (otp) payload.delivery_otp = otp;
      const res = await api.post(`delivery/orders/${orderId}/status/`, payload);
      toast.success(newStatus === 'OUT_FOR_DELIVERY' ? 'Order picked up! Deliver to customer.' : 'Delivery completed! 🎉');
      if (newStatus === 'DELIVERED') {
        setCompletedOrderPayout(res.data.rider_payout || 45);
        setCelebrationOpen(true);
        setOtpModalOpen(false);
        setEnteredOtp('');
      }
      await fetchAll();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not update status');
      if (newStatus === 'DELIVERED' && !otp) {
        setPendingOrderId(orderId);
        setOtpModalOpen(true);
      }
    } finally {
      setStatusUpdating(false);
    }
  };

  const handleManualCheckIn = async (stage) => {
    if (!activeOrder) return;
    try {
      const coords = position || { lat: activeOrder.restaurant_lat, lng: activeOrder.restaurant_lng };
      await api.post(`delivery/orders/${activeOrder.id}/location/`, {
        lat: coords.lat,
        lng: coords.lng,
        source: 'MANUAL',
        manual_stage: stage,
      });
      toast.success(`Check-in recorded: ${stage.replace('_', ' ')}`);
      await fetchMyOrders();
    } catch {
      toast.error('Failed to record manual check-in');
    }
  };

  const tabs = [
    { id: 'orders', label: 'Deliveries', count: activeOrder ? 1 : availableOrders.length },
    { id: 'earnings', label: 'Earnings' },
    { id: 'history', label: 'History', count: pastOrders.length },
  ];

  return (
    <div style={{ maxWidth: 840, margin: '0 auto', paddingBottom: '6rem' }}>
      {/* Top Rider Header */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          padding: '1.25rem 1.5rem',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '1.5rem',
          flexWrap: 'wrap',
          gap: 12,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div
            style={{
              width: 46,
              height: 46,
              borderRadius: '50%',
              background: isOnline ? 'var(--success-bg)' : 'var(--danger-bg)',
              color: isOnline ? 'var(--success)' : 'var(--danger)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Bike size={24} />
          </div>
          <div>
            <h2 style={{ fontSize: '1.2rem', color: 'var(--ink)' }}>Delivery Partner Portal</h2>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
              Status:{' '}
              <strong style={{ color: isOnline ? 'var(--success)' : 'var(--danger)' }}>
                {isOnline ? 'ONLINE & READY' : 'OFFLINE'}
              </strong>
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <Toggle
            id="rider-online-toggle"
            checked={isOnline}
            onChange={handleToggleOnline}
            label={isOnline ? 'Go Offline' : 'Go Online'}
          />
        </div>
      </div>

      {/* Tabs */}
      <div style={{ marginBottom: '1.5rem' }}>
        <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} variant="pill" />
      </div>

      {/* Tab 1: Orders / Active Delivery */}
      {activeTab === 'orders' && (
        <div>
          {/* Active Order Card */}
          {activeOrder ? (
            <div
              style={{
                background: 'var(--surface)',
                borderRadius: 'var(--radius-lg)',
                border: '2px solid var(--primary)',
                boxShadow: 'var(--shadow-md)',
                overflow: 'hidden',
                marginBottom: '1.5rem',
              }}
            >
              <div
                style={{
                  background: 'var(--primary)',
                  color: '#FFFFFF',
                  padding: '12px 18px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <span style={{ fontWeight: 800, fontSize: '1rem' }}>
                  ACTIVE DELIVERY #{activeOrder.id}
                </span>
                <span
                  style={{
                    background: 'rgba(255,255,255,0.25)',
                    padding: '2px 10px',
                    borderRadius: 999,
                    fontSize: '0.8rem',
                    fontWeight: 700,
                  }}
                >
                  PAYOUT: ₹{activeOrder.rider_payout}
                </span>
              </div>

              <div style={{ padding: '1.25rem' }}>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16, marginBottom: '1.25rem' }}>
                  {/* Pickup Info */}
                  <div style={{ background: 'var(--bg)', padding: '12px', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
                      PICKUP FROM
                    </div>
                    <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--ink)', marginTop: 2 }}>
                      {activeOrder.restaurant_name}
                    </div>
                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 2 }}>
                      {activeOrder.restaurant_address}
                    </div>
                  </div>

                  {/* Drop Info */}
                  <div style={{ background: 'var(--bg)', padding: '12px', borderRadius: 'var(--radius-sm)' }}>
                    <div style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>
                      DELIVER TO
                    </div>
                    <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--ink)', marginTop: 2 }}>
                      {activeOrder.customer_username}
                    </div>
                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 2 }}>
                      {activeOrder.address}
                    </div>
                  </div>
                </div>

                {activeOrder.instructions && (
                  <div
                    style={{
                      background: 'var(--warning-bg)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '8px 12px',
                      fontSize: '0.85rem',
                      color: 'var(--warning)',
                      marginBottom: '1rem',
                      fontWeight: 600,
                    }}
                  >
                    📝 Customer Note: "{activeOrder.instructions}"
                  </div>
                )}

                {/* Tracking Mode Switch */}
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem', backgroundColor: 'var(--bg)', padding: '0.5rem 0.75rem', borderRadius: 'var(--radius-md)' }}>
                  <div style={{ fontSize: '0.82rem', fontWeight: 700 }}>
                    Tracking Mode: <span style={{ color: trackingMode === 'GPS' ? 'var(--success)' : 'var(--primary)' }}>{trackingMode === 'GPS' ? 'Auto GPS Streaming' : 'Manual Stage Check-ins'}</span>
                  </div>
                  <div style={{ display: 'flex', gap: 4 }}>
                    <button
                      type="button"
                      onClick={() => setTrackingMode('GPS')}
                      style={{
                        padding: '3px 8px',
                        borderRadius: 999,
                        border: 'none',
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        backgroundColor: trackingMode === 'GPS' ? 'var(--success)' : 'transparent',
                        color: trackingMode === 'GPS' ? '#fff' : 'var(--muted)',
                        cursor: 'pointer',
                      }}
                    >
                      GPS
                    </button>
                    <button
                      type="button"
                      onClick={() => setTrackingMode('MANUAL')}
                      style={{
                        padding: '3px 8px',
                        borderRadius: 999,
                        border: 'none',
                        fontSize: '0.75rem',
                        fontWeight: 700,
                        backgroundColor: trackingMode === 'MANUAL' ? 'var(--primary)' : 'transparent',
                        color: trackingMode === 'MANUAL' ? '#fff' : 'var(--muted)',
                        cursor: 'pointer',
                      }}
                    >
                      Manual
                    </button>
                  </div>
                </div>

                {/* Manual Stage Check-in Buttons */}
                {trackingMode === 'MANUAL' && (
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: '1rem' }}>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleManualCheckIn('REACHED_RESTAURANT')}
                    >
                      📍 Reached Kitchen
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleManualCheckIn('PICKED_UP')}
                    >
                      📦 Picked Up Food
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleManualCheckIn('NEAR_CUSTOMER')}
                    >
                      🔔 Near Customer
                    </Button>
                  </div>
                )}

                {/* Map */}
                <div style={{ marginBottom: '1.25rem' }}>
                  <LiveMap order={activeOrder} role="delivery" />
                </div>

                {/* Action Buttons */}
                <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                  <a
                    href={`https://www.google.com/maps/dir/?api=1&destination=${activeOrder.dest_lat},${activeOrder.dest_lng}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      padding: '10px 18px',
                      borderRadius: 'var(--radius-pill)',
                      border: '1.5px solid var(--border)',
                      color: 'var(--ink)',
                      fontWeight: 700,
                      fontSize: '0.9rem',
                    }}
                  >
                    <Navigation size={16} /> Google Maps
                  </a>

                  <a
                    href={`tel:${activeOrder.customer_phone}`}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      padding: '10px 18px',
                      borderRadius: 'var(--radius-pill)',
                      border: '1.5px solid var(--border)',
                      color: 'var(--ink)',
                      fontWeight: 700,
                      fontSize: '0.9rem',
                    }}
                  >
                    <Phone size={16} /> Call Customer
                  </a>

                  {activeOrder.status === 'READY' && (
                    <Button
                      variant="primary"
                      size="md"
                      loading={statusUpdating}
                      onClick={() => handleUpdateStatus(activeOrder.id, 'OUT_FOR_DELIVERY')}
                      style={{ flex: 1, minWidth: 160 }}
                    >
                      Confirm Food Picked Up →
                    </Button>
                  )}

                  {activeOrder.status === 'OUT_FOR_DELIVERY' && (
                    <Button
                      variant="primary"
                      size="md"
                      loading={statusUpdating}
                      onClick={() => handleUpdateStatus(activeOrder.id, 'DELIVERED')}
                      style={{ flex: 1, minWidth: 160, background: 'var(--success)' }}
                    >
                      Complete Delivery (Delivered) ✓
                    </Button>
                  )}
                </div>
              </div>
            </div>
          ) : !isOnline ? (
            <EmptyState
              icon={Power}
              title="You are currently Offline"
              subtitle="Turn the toggle above to Go Online and receive nearby food delivery requests."
              actionLabel="Go Online Now"
              onAction={() => handleToggleOnline(true)}
            />
          ) : availableOrders.length === 0 ? (
            <EmptyState
              icon={Bike}
              title="Searching for ready orders..."
              subtitle="As soon as restaurants in Chennai pack their food, requests will pop up right here."
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <h3 style={{ fontSize: '1.15rem' }}>Available Delivery Requests ({availableOrders.length})</h3>
              {availableOrders.map((ord) => (
                <div
                  key={ord.id}
                  style={{
                    background: 'var(--surface)',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid var(--border)',
                    boxShadow: 'var(--shadow-sm)',
                    padding: '1.25rem',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 12,
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                    <div>
                      <h4 style={{ fontSize: '1.1rem', color: 'var(--ink)' }}>{ord.restaurant_name}</h4>
                      <p style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>Order #{ord.id}</p>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <span
                        style={{
                          display: 'inline-block',
                          padding: '4px 12px',
                          borderRadius: 'var(--radius-pill)',
                          background: 'var(--success-bg)',
                          color: 'var(--success)',
                          fontWeight: 800,
                          fontSize: '0.95rem',
                        }}
                      >
                        ₹{ord.rider_payout || 45} Payout
                      </span>
                    </div>
                  </div>

                  <div style={{ fontSize: '0.85rem', color: 'var(--muted)', lineHeight: 1.5 }}>
                    <div>📍 <strong>Pickup:</strong> {ord.restaurant_address}</div>
                    <div>🏠 <strong>Drop:</strong> {ord.address}</div>
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'flex-end', paddingTop: 8, borderTop: '1px solid var(--border)' }}>
                    <Button
                      variant="primary"
                      size="md"
                      loading={acceptingId === ord.id}
                      onClick={() => handleAcceptOrder(ord.id)}
                    >
                      Accept Delivery
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Earnings */}
      {activeTab === 'earnings' && earnings && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {/* Key Metrics Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem' }}>
            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '1.25rem' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>Today's Earnings</div>
              <div style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--primary)', marginTop: 4 }}>
                ₹{earnings.today.toFixed(2)}
              </div>
            </div>

            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '1.25rem' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>This Week</div>
              <div style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--ink)', marginTop: 4 }}>
                ₹{earnings.week.toFixed(2)}
              </div>
            </div>

            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '1.25rem' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>Total Deliveries</div>
              <div style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--ink)', marginTop: 4 }}>
                {earnings.deliveries_count}
              </div>
            </div>

            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: 'var(--radius-md)', padding: '1.25rem' }}>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>Tips Received</div>
              <div style={{ fontSize: '1.8rem', fontWeight: 800, color: 'var(--success)', marginTop: 4 }}>
                ₹{earnings.tips.toFixed(2)}
              </div>
            </div>
          </div>

          {/* SVG Weekly Bar Chart */}
          {earnings.daily_breakdown && (
            <div
              style={{
                background: 'var(--surface)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--radius-lg)',
                padding: '1.5rem',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <h3 style={{ fontSize: '1.1rem', marginBottom: '1.5rem' }}>Weekly Earnings Breakdown</h3>
              <div style={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-between', height: 180, gap: 12, paddingBottom: 24, position: 'relative' }}>
                {earnings.daily_breakdown.map((d, i) => {
                  const maxAmt = Math.max(...earnings.daily_breakdown.map((x) => x.amount), 100);
                  const heightPct = Math.max(10, (d.amount / maxAmt) * 100);

                  return (
                    <div key={i} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%', justifyContent: 'flex-end' }}>
                      <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--muted)', marginBottom: 4 }}>
                        ₹{d.amount.toFixed(0)}
                      </span>
                      <div
                        style={{
                          width: '100%',
                          maxWidth: 36,
                          height: `${heightPct}%`,
                          borderRadius: '6px 6px 0 0',
                          background: d.amount > 0 ? 'var(--primary)' : 'var(--border)',
                          transition: 'height 0.4s ease',
                        }}
                      />
                      <span style={{ position: 'absolute', bottom: 0, fontSize: '0.75rem', fontWeight: 600, color: 'var(--muted)' }}>
                        {d.day}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Recent Payouts List */}
          <div
            style={{
              background: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--radius-lg)',
              padding: '1.5rem',
            }}
          >
            <h3 style={{ fontSize: '1.1rem', marginBottom: '1rem' }}>Recent Trip Payouts</h3>
            {earnings.recent_payouts?.length === 0 ? (
              <p style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>No recent payouts logged yet.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {earnings.recent_payouts?.map((p) => (
                  <div
                    key={p.order_id}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      padding: '10px 0',
                      borderBottom: '1px solid var(--border)',
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 600, fontSize: '0.95rem' }}>{p.restaurant}</div>
                      <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                        Order #{p.order_id} • {new Date(p.date).toLocaleDateString()}
                      </div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{ fontWeight: 800, color: 'var(--success)', fontSize: '1rem' }}>
                        +₹{p.payout.toFixed(2)}
                      </div>
                      {p.tip > 0 && (
                        <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                          incl. ₹{p.tip} tip
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 3: History */}
      {activeTab === 'history' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {pastOrders.length === 0 ? (
            <EmptyState
              icon={Clock}
              title="No delivery history yet"
              subtitle="Completed delivery trips will be recorded here for your reference."
            />
          ) : (
            pastOrders.map((ord) => (
              <div
                key={ord.id}
                style={{
                  background: 'var(--surface)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border)',
                  padding: '1.25rem',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <div>
                  <div style={{ fontWeight: 700, fontSize: '1rem' }}>{ord.restaurant_name}</div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
                    Order #{ord.id} • {new Date(ord.created_at).toLocaleDateString()}
                  </div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 4 }}>
                    Drop: {ord.address}
                  </div>
                </div>

                <div style={{ textAlign: 'right' }}>
                  <span
                    style={{
                      display: 'inline-block',
                      padding: '3px 10px',
                      borderRadius: 999,
                      background: 'var(--success-bg)',
                      color: 'var(--success)',
                      fontWeight: 700,
                      fontSize: '0.85rem',
                      marginBottom: 4,
                    }}
                  >
                    DELIVERED
                  </span>
                  <div style={{ fontWeight: 800, fontSize: '0.98rem', color: 'var(--ink)' }}>
                    ₹{ord.rider_payout || 45}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Celebration Modal on Delivery Done */}
      <Modal
        isOpen={celebrationOpen}
        onClose={() => setCelebrationOpen(false)}
        title="Delivery Completed!"
      >
        <div style={{ textAlign: 'center', padding: '1rem 0' }}>
          <motion.div
            initial={{ scale: 0, rotate: -20 }}
            animate={{ scale: 1, rotate: 0 }}
            transition={{ type: 'spring', damping: 12 }}
            style={{
              width: 80,
              height: 80,
              borderRadius: '50%',
              background: 'var(--success)',
              color: '#FFFFFF',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 1.25rem',
              boxShadow: '0 8px 24px rgba(27, 166, 114, 0.3)',
            }}
          >
            <Award size={44} />
          </motion.div>

          <h2 style={{ fontSize: '1.5rem', marginBottom: '0.5rem' }}>Great job! 🎉</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.95rem', marginBottom: '1.5rem' }}>
            You earned <strong>₹{completedOrderPayout}</strong> for this delivery.
          </p>

          <Button variant="primary" fullWidth onClick={() => setCelebrationOpen(false)}>
            Ready for Next Order →
          </Button>
        </div>
      </Modal>

      {/* 4-digit Delivery OTP Input Modal */}
      {otpModalOpen && pendingOrderId && (
        <Modal
          isOpen={true}
          onClose={() => setOtpModalOpen(false)}
          title="Verify Delivery Handover OTP"
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', textAlign: 'center' }}>
            <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--muted)' }}>
              Ask the customer for the 4-digit verification code shown on their tracking screen:
            </p>

            <input
              type="text"
              maxLength={4}
              placeholder="• • • •"
              value={enteredOtp}
              onChange={(e) => setEnteredOtp(e.target.value.replace(/\D/g, ''))}
              style={{
                width: '180px',
                margin: '0 auto',
                fontSize: '2rem',
                textAlign: 'center',
                letterSpacing: '12px',
                padding: '0.5rem 1rem',
                borderRadius: 'var(--radius-md)',
                border: '2px solid var(--primary)',
                fontFamily: 'monospace',
                fontWeight: 800,
                color: 'var(--ink)',
              }}
              autoFocus
            />

            <div style={{ display: 'flex', justifyContent: 'center', gap: 10, marginTop: '0.5rem' }}>
              <Button variant="ghost" onClick={() => setOtpModalOpen(false)} disabled={statusUpdating}>
                Cancel
              </Button>
              <Button
                variant="primary"
                loading={statusUpdating}
                disabled={enteredOtp.length < 4}
                onClick={() => handleUpdateStatus(pendingOrderId, 'DELIVERED', enteredOtp)}
              >
                Verify & Complete Delivery
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
