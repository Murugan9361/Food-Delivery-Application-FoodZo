import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  Clock, Phone, ChevronDown, ChevronUp, MapPin, ShieldAlert,
  XCircle, CheckCircle2, RotateCcw, ArrowLeft, MessageSquare,
  Star, Send, Bike, Shield, Smartphone, RefreshCw
} from 'lucide-react';
import api from '../api';
import LiveMap from '../components/LiveMap';
import Stepper from '../components/ui/Stepper';
import Button from '../components/ui/Button';
import Skeleton from '../components/ui/Skeleton';
import Modal from '../components/ui/Modal';
import AddressPicker from '../components/AddressPicker';
import RazorpayQrModal from '../components/RazorpayQrModal';
import usePolling from '../hooks/usePolling';
import useLiveLocation from '../hooks/useLiveLocation';
import toast from 'react-hot-toast';

const ACTIVE_STATUSES = ['PLACED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY'];
const SHARE_STATUSES = ['READY', 'OUT_FOR_DELIVERY'];

export default function TrackOrder() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [sharing, setSharing] = useState(true);
  const [billOpen, setBillOpen] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  // Manual vs Auto GPS Tracking
  const [locationMode, setLocationMode] = useState('GPS');
  const [manualModalOpen, setManualModalOpen] = useState(false);
  const [pendingPin, setPendingPin] = useState(null);
  const [confirmDistanceModal, setConfirmDistanceModal] = useState(null);
  const [updatingPin, setUpdatingPin] = useState(false);

  // Masked Proxy Call
  const [callModalOpen, setCallModalOpen] = useState(false);
  const [callData, setCallData] = useState(null);

  // In-App Chat
  const [chatOpen, setChatOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState([]);
  const [newChatText, setNewChatText] = useState('');

  // Rate Rider
  const [rateModalOpen, setRateModalOpen] = useState(false);
  const [selectedRating, setSelectedRating] = useState(5);
  const [rateComment, setRateComment] = useState('');
  const [selectedTags, setSelectedTags] = useState([]);
  const [submittingRate, setSubmittingRate] = useState(false);
  const [razorpayModalOpen, setRazorpayModalOpen] = useState(false);

  // OTP Resend & Cooldown
  const [resendCooldown, setResendCooldown] = useState(0);
  const [regeneratingOtp, setRegeneratingOtp] = useState(false);

  // Rider Address Marking & Drop Point State (Part B)
  const [pins, setPins] = useState([]);
  const [pinResponding, setPinResponding] = useState(false);
  const latestPin = pins && pins.length > 0 ? pins[0] : null;

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  const maskPhone = (ph) => {
    if (!ph) return '+91******10';
    const s = String(ph).trim();
    if (s.length >= 10) {
      const last2 = s.slice(-2);
      const prefix = s.startsWith('+') ? s.slice(0, 3) : '+91';
      return `${prefix}******${last2}`;
    }
    return '+91******10';
  };

  const handleResendOtp = async () => {
    if (resendCooldown > 0 || regeneratingOtp) return;
    setRegeneratingOtp(true);
    try {
      const res = await api.post(`orders/${id}/otp/regenerate/`);
      setOrder((prev) => ({
        ...prev,
        delivery_otp: res.data.delivery_otp,
        otp_regenerate_count: res.data.otp_regenerate_count,
      }));
      setResendCooldown(60);
      toast.success(res.data.message || 'New verification code sent to your phone and email!');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to regenerate verification code');
    } finally {
      setRegeneratingOtp(false);
    }
  };

  const handleOpenCall = async () => {
    try {
      const res = await api.post(`customer/orders/${id}/call/`);
      setCallData(res.data);
      setCallModalOpen(true);
    } catch {
      toast.error('Could not initiate masked call relay');
    }
  };

  const fetchChatMessages = useCallback(async () => {
    try {
      const res = await api.get(`customer/orders/${id}/messages/`);
      setChatMessages(res.data);
    } catch {}
  }, [id]);

  const fetchPins = useCallback(async () => {
    if (!id) return;
    try {
      const res = await api.get(`orders/${id}/pins/`);
      setPins(res.data || []);
    } catch {}
  }, [id]);

  const handlePinResponse = async (action, lat = null, lng = null, note = '') => {
    if (!latestPin?.id) return;
    setPinResponding(true);
    try {
      const payload = {
        pin_id: latestPin.id,
        action,
      };
      if (action === 'adjust' && lat != null && lng != null) {
        payload.lat = lat;
        payload.lng = lng;
        payload.note = note;
      }
      const res = await api.post(`orders/${id}/pin-response/`, payload);
      toast.success(res.data.detail || `Drop point ${action}ed!`);
      fetchPins();
      fetchOrder();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to submit response');
    } finally {
      setPinResponding(false);
    }
  };

  const handleOpenChat = () => {
    fetchChatMessages();
    setChatOpen(true);
  };

  const handleSendChatMessage = async () => {
    if (!newChatText.trim()) return;
    try {
      const res = await api.post(`customer/orders/${id}/messages/`, { text: newChatText });
      setChatMessages((prev) => [...prev, res.data]);
      setNewChatText('');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to send message');
    }
  };

  usePolling(fetchChatMessages, 3500, {
    enabled: Boolean(chatOpen && order && order.status !== 'DELIVERED'),
    pauseWhenHidden: false,
  });

  const handleRateRider = async () => {
    setSubmittingRate(true);
    try {
      const fullComment = [
        selectedTags.join(', '),
        rateComment.trim()
      ].filter(Boolean).join(' - ');

      await api.post(`customer/orders/${id}/rate-rider/`, {
        rating: selectedRating,
        comment: fullComment || 'Great delivery!',
      });
      toast.success('Thank you! Rider rated successfully. ⭐');
      setRateModalOpen(false);
      fetchOrder();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not submit rating');
    } finally {
      setSubmittingRate(false);
    }
  };

  const { position, error: geoError } = useLiveLocation();
  const lastSentPos = useRef(null);
  const lastSentTime = useRef(0);

  const handleSaveManualLocation = async (confirmed = false) => {
    if (!pendingPin) return;
    setUpdatingPin(true);
    try {
      await api.post(`orders/${id}/customer-location/`, {
        lat: pendingPin.lat,
        lng: pendingPin.lng,
        source: 'MANUAL',
        confirmed: confirmed,
      });
      if (latestPin?.id && latestPin.customer_status === 'PENDING') {
        api.post(`orders/${id}/pin-response/`, {
          pin_id: latestPin.id,
          action: 'adjust',
          lat: pendingPin.lat,
          lng: pendingPin.lng,
        }).catch(() => {});
      }
      toast.success('Delivery pin updated successfully!');
      setManualModalOpen(false);
      setConfirmDistanceModal(null);
      fetchOrder();
      fetchPins();
    } catch (err) {
      if (err.response?.data?.requires_confirmation) {
        setConfirmDistanceModal(err.response.data.detail);
      } else {
        toast.error(err.response?.data?.detail || 'Failed to update location');
      }
    } finally {
      setUpdatingPin(false);
    }
  };

  const fetchOrder = useCallback(async () => {
    try {
      const res = await api.get(`orders/${id}/`);
      setOrder(res.data);
    } catch {
      setError('Order not found or access denied');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchOrder();
    fetchPins();
  }, [fetchOrder, fetchPins]);

  const isActive = order && ACTIVE_STATUSES.includes(order.status);
  const isShareState = order && SHARE_STATUSES.includes(order.status);

  // Poll every 5s while active
  usePolling(fetchOrder, isActive ? 5000 : 15000, {
    enabled: Boolean(order && order.status !== 'DELIVERED' && order.status !== 'CANCELLED'),
    pauseWhenHidden: true,
  });
  usePolling(fetchPins, 5000, {
    enabled: Boolean(order && order.status !== 'DELIVERED' && order.status !== 'CANCELLED'),
    pauseWhenHidden: false,
  });

  // Stream Customer Live Location when in READY or OUT_FOR_DELIVERY
  useEffect(() => {
    if (!position || !isShareState || !sharing) return;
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

    if (document.hidden) return;

    api.post(`orders/${id}/customer-location/`, { lat: position.lat, lng: position.lng })
      .catch(() => {});
  }, [position, isShareState, sharing, id]);

  const handleCancelOrder = async () => {
    if (!window.confirm('Are you sure you want to cancel this order?')) return;
    setCancelling(true);
    try {
      await api.post(`orders/${id}/cancel/`);
      toast.success('Order cancelled');
      await fetchOrder();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not cancel order');
    } finally {
      setCancelling(false);
    }
  };

  if (loading) {
    return (
      <div style={{ maxWidth: 800, margin: '0 auto', padding: '1rem' }}>
        <Skeleton height={250} borderRadius="var(--radius-lg)" style={{ marginBottom: '1.5rem' }} />
        <Skeleton height={100} borderRadius="var(--radius-md)" style={{ marginBottom: '1rem' }} />
        <Skeleton height={140} borderRadius="var(--radius-md)" />
      </div>
    );
  }

  if (error || !order) {
    return (
      <div style={{ textAlign: 'center', padding: '4rem 1rem' }}>
        <h3>{error || 'Order not found'}</h3>
        <Button variant="primary" style={{ marginTop: '1rem' }} onClick={() => navigate('/orders')}>
          Back to Orders
        </Button>
      </div>
    );
  }

  const isDelivered = order.status === 'DELIVERED';
  const isCancelled = order.status === 'CANCELLED';

  return (
    <div style={{ maxWidth: 1140, margin: '0 auto', padding: '0 1rem 6rem' }}>
      {/* Back button */}
      <button
        type="button"
        onClick={() => navigate('/orders')}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          color: 'var(--muted)',
          fontSize: '0.88rem',
          fontWeight: 600,
          marginBottom: '1rem',
          cursor: 'pointer',
          background: 'none',
          border: 'none',
        }}
      >
        <ArrowLeft size={16} /> All Orders
      </button>

      <div className="track-order-grid">
        {/* Left Column: Progress, Steppers, OTP & Map */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {/* Top Status Header */}
          <div
            style={{
              background: 'var(--surface)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--border)',
              boxShadow: 'var(--shadow-sm)',
              padding: '1.25rem 1.5rem',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 10 }}>
              <div>
                <h1 style={{ fontSize: '1.45rem', color: 'var(--ink)', margin: '0 0 4px' }}>
                  {isDelivered
                    ? 'Order Delivered! 🎉'
                    : isCancelled
                    ? 'Order Cancelled'
                    : 'Arriving in ~' + (order.estimated_minutes || 30) + ' mins'}
                </h1>
                <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: 0 }}>
                  Order #{order.id} from <strong>{order.restaurant_name}</strong>
                </p>
              </div>

              {order.status === 'PLACED' && (
                <Button
                  variant="outline"
                  size="sm"
                  icon={XCircle}
                  loading={cancelling}
                  onClick={handleCancelOrder}
                  style={{ color: 'var(--danger)', borderColor: 'var(--danger)' }}
                >
                  Cancel Order
                </Button>
              )}
            </div>

            {/* Overall Order Status Stepper */}
            <div style={{ marginTop: '1rem' }}>
              <Stepper status={order.status} orientation="horizontal" />
            </div>
          </div>

          {/* Rider Delivery Progression Stepper (When rider is assigned) */}
          {order.delivery_partner_username && order.status !== 'CANCELLED' && (
            <div
              style={{
                backgroundColor: 'var(--surface)',
                borderRadius: 'var(--radius-lg)',
                padding: '1.25rem 1.5rem',
                border: '1px solid var(--border)',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.85rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 800, fontSize: '0.92rem' }}>
                  <span>🛵</span>
                  <span>RIDER LIVE DELIVERY PROGRESS</span>
                </div>
                <span
                  style={{
                    backgroundColor: 'rgba(255,107,53,0.1)',
                    color: 'var(--primary)',
                    padding: '3px 9px',
                    borderRadius: 999,
                    fontSize: '0.75rem',
                    fontWeight: 800,
                  }}
                >
                  {order.delivery_step?.replace('_', ' ') || 'ASSIGNED'}
                </span>
              </div>

              {/* Step progression indicators */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 6, textAlign: 'center' }}>
                {[
                  { key: 'ASSIGNED', label: 'Assigned', icon: '1' },
                  { key: 'REACHED_RESTAURANT', label: 'At Store', icon: '2' },
                  { key: 'PICKED_UP', label: 'On Way', icon: '3' },
                  { key: 'REACHED_CUSTOMER', label: 'Arrived', icon: '4' },
                  { key: 'DELIVERED', label: 'Delivered', icon: '✓' },
                ].map((st, idx) => {
                  const stepOrder = ['ASSIGNED', 'REACHED_RESTAURANT', 'PICKED_UP', 'REACHED_CUSTOMER', 'DELIVERED'];
                  const currIdx = stepOrder.indexOf(order.delivery_step || 'ASSIGNED');
                  const isDone = currIdx >= idx || isDelivered;
                  const isCurrent = currIdx === idx && !isDelivered;

                  return (
                    <div key={st.key} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                      <div
                        style={{
                          width: 28,
                          height: 28,
                          borderRadius: '50%',
                          backgroundColor: isDone ? (isCurrent ? 'var(--primary)' : 'var(--success)') : 'var(--border)',
                          color: isDone ? '#fff' : 'var(--muted)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: '0.75rem',
                          fontWeight: 800,
                          boxShadow: isCurrent ? '0 0 0 4px rgba(255,107,53,0.2)' : 'none',
                          transition: 'all 0.2s ease',
                        }}
                      >
                        {st.icon}
                      </div>
                      <span
                        style={{
                          fontSize: '0.68rem',
                          fontWeight: isCurrent || isDone ? 700 : 500,
                          color: isCurrent ? 'var(--primary)' : isDone ? 'var(--ink)' : 'var(--muted)',
                          marginTop: 4,
                          lineHeight: 1.2,
                        }}
                      >
                        {st.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* 4-digit Delivery Verification OTP Card */}
          {order.delivery_otp && (order.status === 'READY' || order.status === 'OUT_FOR_DELIVERY') && (
            <div
              style={{
                backgroundColor: 'rgba(27, 166, 114, 0.08)',
                border: '2px dashed var(--success)',
                borderRadius: 'var(--radius-lg)',
                padding: '1.25rem 1.5rem',
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
              }}
            >
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: 12,
                }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 800, color: 'var(--success)', fontSize: '0.95rem' }}>
                    <CheckCircle2 size={18} />
                    <span>DELIVERY VERIFICATION OTP</span>
                  </div>
                  <p style={{ margin: '0.25rem 0 0', fontSize: '0.82rem', color: 'var(--muted)' }}>
                    Share this 4-digit secret PIN with your delivery partner to verify handover.
                  </p>
                </div>

                <div
                  style={{
                    backgroundColor: 'var(--surface)',
                    border: '2px solid var(--success)',
                    padding: '0.5rem 1.25rem',
                    borderRadius: 'var(--radius-md)',
                    fontSize: '1.6rem',
                    fontWeight: 900,
                    letterSpacing: '6px',
                    color: 'var(--success)',
                    fontFamily: 'monospace',
                  }}
                >
                  {order.delivery_otp}
                </div>
              </div>

              {/* Masked Notification Indicator & Resend Action */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: 10,
                  paddingTop: '0.75rem',
                  borderTop: '1px solid rgba(27, 166, 114, 0.2)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.8rem', color: 'var(--ink)' }}>
                  <Smartphone size={15} color="var(--success)" />
                  <span>
                    Delivery verification code sent to <strong>{maskPhone(order.phone)}</strong> and your email
                  </span>
                </div>

                {order.status === 'OUT_FOR_DELIVERY' && (
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <Button
                      variant="outline"
                      size="sm"
                      icon={<RefreshCw size={13} className={regeneratingOtp ? 'spin' : ''} />}
                      onClick={handleResendOtp}
                      disabled={resendCooldown > 0 || (order.otp_regenerate_count || 0) >= 3 || regeneratingOtp}
                      style={{ fontSize: '0.78rem', padding: '0.35rem 0.75rem' }}
                    >
                      {resendCooldown > 0
                        ? `Resend in ${resendCooldown}s`
                        : regeneratingOtp
                        ? 'Sending...'
                        : (order.otp_regenerate_count || 0) >= 3
                        ? 'Limit Reached'
                        : `Resend Code (${Math.max(0, 3 - (order.otp_regenerate_count || 0))} left)`}
                    </Button>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Part B: Rider Drop Point Confirmation Banner */}
          {latestPin && latestPin.customer_status === 'PENDING' && (
            <div
              style={{
                backgroundColor: 'rgba(255, 107, 53, 0.08)',
                border: '2px solid var(--primary)',
                borderRadius: 'var(--radius-lg)',
                padding: '1.25rem 1.5rem',
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 800, color: 'var(--primary)', fontSize: '0.98rem' }}>
                <MapPin size={20} />
                <span>Your rider marked a drop point. Is this right?</span>
              </div>
              <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--ink)' }}>
                Rider noted:{' '}
                <strong>
                  {[
                    latestPin.landmark && `Landmark: ${latestPin.landmark}`,
                    latestPin.gate && `Gate: ${latestPin.gate}`,
                    latestPin.floor && `Floor: ${latestPin.floor}`,
                    latestPin.note && `"${latestPin.note}"`,
                  ].filter(Boolean).join(' • ') || 'Exact drop location specified on map'}
                </strong>
              </p>
              <div style={{ display: 'flex', gap: 10, marginTop: 4 }}>
                <Button
                  variant="primary"
                  size="sm"
                  style={{ flex: 1 }}
                  loading={pinResponding}
                  onClick={() => handlePinResponse('approve')}
                >
                  Approve Drop Point
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  style={{ flex: 1 }}
                  loading={pinResponding}
                  onClick={() => {
                    setPendingPin({
                      lat: parseFloat(latestPin.lat),
                      lng: parseFloat(latestPin.lng),
                      address: order.address,
                    });
                    setManualModalOpen(true);
                  }}
                >
                  Adjust Pin
                </Button>
              </div>
            </div>
          )}

          {latestPin && latestPin.customer_status === 'APPROVED' && (
            <div
              style={{
                backgroundColor: 'rgba(46, 125, 50, 0.08)',
                border: '1px solid rgba(46, 125, 50, 0.3)',
                borderRadius: 'var(--radius-md)',
                padding: '0.75rem 1rem',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                fontSize: '0.82rem',
                color: 'var(--success)',
                fontWeight: 700,
              }}
            >
              <CheckCircle2 size={16} />
              <span>Drop point approved! Your rider is delivering directly to your confirmed location.</span>
            </div>
          )}

          {/* Live Map (when READY or OUT_FOR_DELIVERY) */}
          {(order.status === 'READY' || order.status === 'OUT_FOR_DELIVERY') && (
            <div
              style={{
                background: 'var(--surface)',
                borderRadius: 'var(--radius-lg)',
                border: '1px solid var(--border)',
                boxShadow: 'var(--shadow-sm)',
                padding: '1.25rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
                <h3 style={{ fontSize: '1.05rem', margin: 0, fontWeight: 800 }}>Live Delivery Route</h3>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span
                    style={{
                      fontSize: '0.78rem',
                      color: order.customer_location_source === 'MANUAL' ? 'var(--warning)' : 'var(--success)',
                      fontWeight: 700,
                    }}
                  >
                    ● {order.customer_location_source === 'MANUAL' ? 'MANUAL PIN' : 'LIVE GPS'}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setPendingPin({
                        lat: parseFloat(order.dest_lat),
                        lng: parseFloat(order.dest_lng),
                        address: order.address,
                      });
                      setManualModalOpen(true);
                    }}
                    style={{
                      padding: '4px 10px',
                      borderRadius: 999,
                      border: '1px solid var(--border)',
                      backgroundColor: 'var(--surface)',
                      color: 'var(--ink)',
                      fontSize: '0.75rem',
                      fontWeight: 600,
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: 4,
                    }}
                  >
                    <MapPin size={12} /> Adjust Pin
                  </button>
                </div>
              </div>
              <LiveMap order={order} role="customer" />
            </div>
          )}

          {/* Live GPS Sharing Control */}
          {isShareState && (
            <div
              style={{
                background: 'var(--primary-light)',
                borderRadius: 'var(--radius-md)',
                padding: '12px 16px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 12,
              }}
            >
              <div>
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontWeight: 600, fontSize: '0.88rem', color: 'var(--primary-dark)' }}>
                  <input
                    type="checkbox"
                    checked={sharing}
                    onChange={(e) => setSharing(e.target.checked)}
                    style={{ width: 'auto' }}
                  />
                  Share my live location with delivery partner
                </label>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 2 }}>
                  🔒 Stops and clears automatically once delivered.
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Column: Rider Contact, Rate Rider, Bill & Timeline */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {/* Rider Contact Card */}
          {order.delivery_partner_username && (
            <div
              style={{
                background: 'var(--surface)',
                borderRadius: 'var(--radius-lg)',
                border: '1px solid var(--border)',
                boxShadow: 'var(--shadow-sm)',
                padding: '1.25rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                <div
                  style={{
                    width: 50,
                    height: 50,
                    borderRadius: '50%',
                    background: 'var(--primary-light)',
                    color: 'var(--primary)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontWeight: 800,
                    fontSize: '1.25rem',
                    overflow: 'hidden',
                  }}
                >
                  {order.delivery_partner_details?.photo_url ? (
                    <img src={order.delivery_partner_details.photo_url} alt="Rider" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                  ) : (
                    '🚴'
                  )}
                </div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontWeight: 800, fontSize: '1.02rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <span>{order.delivery_partner_details?.name || order.delivery_partner_username}</span>
                    <span style={{ fontSize: '0.82rem', color: 'var(--primary)', display: 'flex', alignItems: 'center', gap: 2 }}>
                      <Star size={13} fill="var(--primary)" /> {order.delivery_partner_details?.rating || 4.8}
                    </span>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 2 }}>
                    {order.delivery_partner_details?.vehicle_type || 'Bike'} {order.delivery_partner_details?.vehicle_number ? `· ${order.delivery_partner_details.vehicle_number}` : ''}
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--success)', fontWeight: 700, marginTop: 2 }}>
                    ✓ Verified Delivery Partner
                  </div>
                </div>
              </div>

              {/* Action Buttons: Masked Call & In-App Chat */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginTop: '1.1rem' }}>
                <button
                  type="button"
                  onClick={handleOpenCall}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: 6,
                    padding: '8px 12px',
                    borderRadius: 'var(--radius-md)',
                    border: '1.5px solid var(--primary)',
                    backgroundColor: 'var(--surface)',
                    color: 'var(--primary)',
                    fontWeight: 700,
                    fontSize: '0.82rem',
                    cursor: 'pointer',
                  }}
                >
                  <Phone size={14} /> Call (Masked)
                </button>

                <button
                  type="button"
                  onClick={handleOpenChat}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: 6,
                    padding: '8px 12px',
                    borderRadius: 'var(--radius-md)',
                    backgroundColor: 'var(--primary)',
                    color: '#fff',
                    border: 'none',
                    fontWeight: 700,
                    fontSize: '0.82rem',
                    cursor: 'pointer',
                  }}
                >
                  <MessageSquare size={14} /> Chat Partner
                </button>
              </div>
            </div>
          )}

          {/* Rate Your Rider Card (Post-delivery) */}
          {isDelivered && order.delivery_partner_username && (
            <div
              style={{
                background: 'linear-gradient(135deg, rgba(255,107,53,0.08), rgba(27,166,114,0.08))',
                borderRadius: 'var(--radius-lg)',
                border: '1px solid rgba(255,107,53,0.2)',
                padding: '1.25rem',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              {order.has_rated_rider ? (
                <div style={{ textAlign: 'center', padding: '0.5rem' }}>
                  <div style={{ fontSize: '1.5rem', marginBottom: 4 }}>⭐</div>
                  <div style={{ fontWeight: 800, fontSize: '0.92rem', color: 'var(--success)' }}>
                    Thank you for rating your delivery partner!
                  </div>
                  <p style={{ margin: '4px 0 0', fontSize: '0.78rem', color: 'var(--muted)' }}>
                    Your feedback helps us reward top performing riders.
                  </p>
                </div>
              ) : (
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                    <span style={{ fontSize: '1.2rem' }}>⭐</span>
                    <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>How was your delivery?</span>
                  </div>
                  <p style={{ margin: '0 0 1rem', fontSize: '0.8rem', color: 'var(--muted)' }}>
                    Rate {order.delivery_partner_details?.name || order.delivery_partner_username} for speedy and safe delivery.
                  </p>
                  <Button
                    variant="primary"
                    style={{ width: '100%', padding: '0.65rem' }}
                    onClick={() => setRateModalOpen(true)}
                  >
                    Rate Delivery Partner
                  </Button>
                </div>
              )}
            </div>
          )}

          {/* Collapsible Bill Details */}
          <div
            style={{
              background: 'var(--surface)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--border)',
              boxShadow: 'var(--shadow-sm)',
              overflow: 'hidden',
            }}
          >
            <button
              type="button"
              onClick={() => setBillOpen(!billOpen)}
              style={{
                width: '100%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '1rem 1.25rem',
                background: 'none',
                border: 'none',
                cursor: 'pointer',
                textAlign: 'left',
              }}
            >
              <div>
                <div style={{ fontWeight: 800, fontSize: '0.95rem' }}>Order & Bill Details</div>
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 2 }}>
                  {order.items?.length || 0} items • Total: ₹{order.total}
                </div>
              </div>
              {billOpen ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
            </button>

            {billOpen && (
              <div style={{ padding: '0 1.25rem 1.25rem', borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 12 }}>
                  {order.items?.map((it) => (
                    <div key={it.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem' }}>
                      <span>{it.quantity}x {it.menu_item_name}</span>
                      <span>₹{(it.price * it.quantity).toFixed(2)}</span>
                    </div>
                  ))}
                </div>

                <div style={{ height: 1, background: 'var(--border)', margin: '8px 0' }} />

                <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.82rem', color: 'var(--muted)' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>Subtotal</span>
                    <span>₹{order.subtotal || order.total}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>Delivery Fee</span>
                    <span>₹{order.delivery_fee || '0.00'}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span>GST & Platform Charges</span>
                    <span>₹{order.tax || '0.00'}</span>
                  </div>
                  {Number(order.discount) > 0 && (
                    <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)', fontWeight: 600 }}>
                      <span>Discount</span>
                      <span>-₹{order.discount}</span>
                    </div>
                  )}
                  {Number(order.tip) > 0 && (
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span>Rider Tip</span>
                      <span>₹{order.tip}</span>
                    </div>
                  )}
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.95rem', fontWeight: 900, color: 'var(--ink)', marginTop: 4 }}>
                    <span>{order.payment_status === 'PAID' ? 'Total Paid' : 'Total Amount'}</span>
                    <span style={{ color: 'var(--primary)' }}>₹{order.total}</span>
                  </div>

                  <div
                    style={{
                      marginTop: 12,
                      padding: '10px 12px',
                      borderRadius: 8,
                      background: 'var(--surface-light, #F8FAFC)',
                      border: '1px solid var(--border)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      flexWrap: 'wrap',
                      gap: 8,
                    }}
                  >
                    <div>
                      <div
                        style={{
                          fontSize: '0.75rem',
                          fontWeight: 700,
                          color: order.payment_status === 'PAID' ? 'var(--success)' : '#D97706',
                        }}
                      >
                        {order.payment_status === 'PAID' ? '✓ PAID ONLINE' : '● PAYMENT DUE (COD)'}
                      </div>
                      <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
                        Method: {order.payment_method || 'COD'}
                      </div>
                    </div>
                    {order.payment_status !== 'PAID' && order.status !== 'CANCELLED' && (
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => setRazorpayModalOpen(true)}
                        style={{ fontSize: '0.75rem', padding: '5px 10px', fontWeight: 700 }}
                      >
                        Pay via Razorpay QR ↗
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Timeline Events Card */}
          {order.events && order.events.length > 0 && (
            <div
              style={{
                background: 'var(--surface)',
                borderRadius: 'var(--radius-lg)',
                border: '1px solid var(--border)',
                boxShadow: 'var(--shadow-sm)',
                padding: '1.25rem',
              }}
            >
              <h3 style={{ fontSize: '1rem', fontWeight: 800, marginBottom: '0.85rem' }}>Order Timeline</h3>
              <Stepper status={order.status} orientation="vertical" />
            </div>
          )}
        </div>
      </div>

      {/* Adjust Pin Modal */}
      {manualModalOpen && pendingPin && (
        <Modal
          isOpen={true}
          onClose={() => setManualModalOpen(false)}
          title="Adjust Exact Delivery Location"
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--muted)' }}>
              Drag the pin or type an address to help the rider find your exact building or gate.
            </p>

            <AddressPicker
              initialAddress={pendingPin.address}
              initialPos={{ lat: pendingPin.lat, lng: pendingPin.lng }}
              onSelect={({ address, lat, lng }) => {
                setPendingPin({ address, lat, lng });
              }}
            />

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 10 }}>
              <Button variant="ghost" onClick={() => setManualModalOpen(false)} disabled={updatingPin}>
                Cancel
              </Button>
              <Button variant="primary" loading={updatingPin} onClick={() => handleSaveManualLocation(false)}>
                Confirm Location Pin
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Distance Confirmation Dialog (>2km) */}
      {confirmDistanceModal && (
        <Modal
          isOpen={true}
          onClose={() => setConfirmDistanceModal(null)}
          title="Confirm Distant Location Change"
        >
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ backgroundColor: 'rgba(245, 166, 35, 0.1)', padding: '1rem', borderRadius: 'var(--radius-md)', color: 'var(--ink)', fontSize: '0.9rem' }}>
              ⚠️ {confirmDistanceModal}
            </div>
            <p style={{ margin: 0, fontSize: '0.85rem', color: 'var(--muted)' }}>
              Moving the delivery pin significantly may affect the rider route and delivery time. Are you sure you want to proceed?
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
              <Button variant="ghost" onClick={() => setConfirmDistanceModal(null)} disabled={updatingPin}>
                Cancel
              </Button>
              <Button variant="primary" loading={updatingPin} onClick={() => handleSaveManualLocation(true)}>
                Yes, Change Pin
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Masked Call Modal */}
      {callModalOpen && callData && (
        <Modal isOpen={true} onClose={() => setCallModalOpen(false)} title="Call Delivery Partner">
          <div style={{ textAlign: 'center', display: 'flex', flexDirection: 'column', gap: '1rem', padding: '1rem 0' }}>
            <div style={{ fontSize: '2.5rem' }}>🛡️</div>
            <div>
              <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>Connecting via Protected Privacy Relay</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: 4 }}>
                {callData.display_number}
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 4 }}>
                Your real phone number is protected and hidden from the rider.
              </div>
            </div>

            <a
              href={`tel:${callData.proxy_number}`}
              style={{
                textDecoration: 'none',
                backgroundColor: 'var(--success)',
                color: '#fff',
                padding: '0.75rem',
                borderRadius: 'var(--radius-md)',
                fontWeight: 800,
                fontSize: '0.95rem',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 8,
              }}
            >
              <Phone size={16} />
              <span>Call via Secure Proxy</span>
            </a>
          </div>
        </Modal>
      )}

      {/* In-App Chat Modal */}
      {chatOpen && (
        <Modal isOpen={true} onClose={() => setChatOpen(false)} title="Chat with Delivery Partner">
          <div style={{ display: 'flex', flexDirection: 'column', height: 360 }}>
            <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 8, paddingRight: 4 }}>
              {chatMessages.length === 0 ? (
                <div style={{ textAlign: 'center', color: 'var(--muted)', fontSize: '0.8rem', marginTop: '2rem' }}>
                  No messages yet. Send a message to coordinate handover.
                </div>
              ) : (
                chatMessages.map((m) => (
                  <div
                    key={m.id}
                    style={{
                      alignSelf: m.sender_role === 'CUSTOMER' ? 'flex-end' : 'flex-start',
                      backgroundColor: m.sender_role === 'CUSTOMER' ? 'var(--primary)' : 'var(--surface)',
                      color: m.sender_role === 'CUSTOMER' ? '#fff' : 'var(--ink)',
                      padding: '0.5rem 0.8rem',
                      borderRadius: 'var(--radius-md)',
                      maxWidth: '75%',
                      fontSize: '0.82rem',
                    }}
                  >
                    <div>{m.text}</div>
                    <div style={{ fontSize: '0.65rem', opacity: 0.8, textAlign: 'right', marginTop: 2 }}>
                      {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                  </div>
                ))
              )}
            </div>

            <div style={{ display: 'flex', gap: 8, marginTop: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
              <input
                type="text"
                placeholder="Type a message..."
                value={newChatText}
                onChange={(e) => setNewChatText(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSendChatMessage()}
                style={{
                  flex: 1,
                  padding: '0.6rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.85rem',
                }}
              />
              <Button variant="primary" icon={<Send size={14} />} onClick={handleSendChatMessage}>
                Send
              </Button>
            </div>
          </div>
        </Modal>
      )}

      {/* Rate Rider Modal */}
      {rateModalOpen && (
        <Modal isOpen={true} onClose={() => setRateModalOpen(false)} title="Rate Delivery Partner">
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', padding: '0.5rem 0' }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>How was your delivery experience with</div>
              <div style={{ fontWeight: 800, fontSize: '1.1rem', marginTop: 2 }}>
                {order.delivery_partner_details?.name || order.delivery_partner_username}?
              </div>
            </div>

            {/* Interactive Stars */}
            <div style={{ display: 'flex', justifyContent: 'center', gap: 10 }}>
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setSelectedRating(star)}
                  style={{
                    background: 'none',
                    border: 'none',
                    cursor: 'pointer',
                    fontSize: '1.8rem',
                    color: star <= selectedRating ? '#F59E0B' : 'var(--border)',
                    transition: 'transform 0.15s ease',
                  }}
                >
                  ★
                </button>
              ))}
            </div>

            {/* Quick Feedback Tags */}
            <div>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--muted)', marginBottom: 6 }}>
                What did they do well?
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {['Super Fast', 'Polite & Friendly', 'Followed Instructions', 'Handled with Care'].map((tag) => {
                  const isSel = selectedTags.includes(tag);
                  return (
                    <button
                      key={tag}
                      type="button"
                      onClick={() => {
                        setSelectedTags((prev) =>
                          isSel ? prev.filter((t) => t !== tag) : [...prev, tag]
                        );
                      }}
                      style={{
                        padding: '4px 10px',
                        borderRadius: 999,
                        border: isSel ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                        backgroundColor: isSel ? 'var(--primary-light)' : 'var(--surface)',
                        color: isSel ? 'var(--primary)' : 'var(--ink)',
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        cursor: 'pointer',
                      }}
                    >
                      {tag}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Comments */}
            <div>
              <textarea
                rows={3}
                placeholder="Leave an optional comment for your delivery partner..."
                value={rateComment}
                onChange={(e) => setRateComment(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.6rem',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  color: 'var(--ink)',
                  fontSize: '0.85rem',
                }}
              />
            </div>

            <Button variant="primary" loading={submittingRate} onClick={handleRateRider}>
              Submit Rating & Feedback
            </Button>
          </div>
        </Modal>
      )}

      {/* Razorpay QR Payment Modal for COD / Pending Payment */}
      {order && (
        <RazorpayQrModal
          isOpen={razorpayModalOpen}
          onClose={() => setRazorpayModalOpen(false)}
          amount={order.total}
          orderId={order.id}
          onPaymentSuccess={() => {
            toast.success('Payment completed via Razorpay! 🎉');
            setRazorpayModalOpen(false);
          }}
        />
      )}

      {/* Responsive layout CSS */}
      <style>{`
        .track-order-grid {
          display: grid;
          grid-template-columns: 1fr;
          gap: 1.5rem;
        }
        @media (min-width: 900px) {
          .track-order-grid {
            grid-template-columns: 1.35fr 1fr;
            align-items: start;
          }
        }
      `}</style>
    </div>
  );
}
