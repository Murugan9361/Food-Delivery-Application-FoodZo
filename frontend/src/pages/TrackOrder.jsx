import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  Clock, Phone, ChevronDown, ChevronUp, MapPin, ShieldAlert,
  XCircle, CheckCircle2, RotateCcw, ArrowLeft
} from 'lucide-react';
import api from '../api';
import LiveMap from '../components/LiveMap';
import Stepper from '../components/ui/Stepper';
import Button from '../components/ui/Button';
import Skeleton from '../components/ui/Skeleton';
import Modal from '../components/ui/Modal';
import AddressPicker from '../components/AddressPicker';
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
      toast.success('Delivery pin updated successfully!');
      setManualModalOpen(false);
      setConfirmDistanceModal(null);
      fetchOrder();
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
  }, [fetchOrder]);

  const isActive = order && ACTIVE_STATUSES.includes(order.status);
  const isShareState = order && SHARE_STATUSES.includes(order.status);

  // Poll every 5s while active
  usePolling(fetchOrder, isActive ? 5000 : 15000, {
    enabled: Boolean(order && order.status !== 'DELIVERED' && order.status !== 'CANCELLED'),
    pauseWhenHidden: true,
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
    <div style={{ maxWidth: 800, margin: '0 auto', paddingBottom: '6rem' }}>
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
        }}
      >
        <ArrowLeft size={16} /> All Orders
      </button>

      {/* Top Status Header */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          padding: '1.25rem 1.5rem',
          marginBottom: '1.5rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <h1 style={{ fontSize: '1.5rem', color: 'var(--ink)' }}>
              {isDelivered
                ? 'Order Delivered! 🎉'
                : isCancelled
                ? 'Order Cancelled'
                : 'Arriving in ~' + (order.estimated_minutes || 30) + ' mins'}
            </h1>
            <p style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>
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

        {/* Stepper */}
        <Stepper status={order.status} orientation="horizontal" />
      </div>

      {/* 4-digit Delivery Verification OTP Card */}
      {order.delivery_otp && (order.status === 'READY' || order.status === 'OUT_FOR_DELIVERY') && (
        <div
          style={{
            backgroundColor: 'rgba(27, 166, 114, 0.08)',
            border: '2px dashed var(--success)',
            borderRadius: 'var(--radius-lg)',
            padding: '1.25rem 1.5rem',
            marginBottom: '1.5rem',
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
            marginBottom: '1.5rem',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10, flexWrap: 'wrap', gap: 8 }}>
            <h3 style={{ fontSize: '1.1rem', margin: 0 }}>Live Delivery Tracker</h3>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span
                style={{
                  fontSize: '0.78rem',
                  color: order.customer_location_source === 'MANUAL' ? 'var(--warning)' : 'var(--success)',
                  fontWeight: 700,
                }}
              >
                ● {order.customer_location_source === 'MANUAL' ? 'MANUAL PIN' : 'AUTO GPS'}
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

      {/* Live GPS Sharing Control */}
      {isShareState && (
        <div
          style={{
            background: 'var(--primary-light)',
            borderRadius: 'var(--radius-md)',
            padding: '12px 16px',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
          }}
        >
          <div>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', fontWeight: 600, fontSize: '0.9rem', color: 'var(--primary-dark)' }}>
              <input
                type="checkbox"
                checked={sharing}
                onChange={(e) => setSharing(e.target.checked)}
                style={{ width: 'auto' }}
              />
              Share my live location with delivery partner
            </label>
            <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 2 }}>
              🔒 Protected by privacy: stops and clears automatically after delivery.
            </div>
          </div>
        </div>
      )}

      {/* Rider Contact Card */}
      {order.delivery_partner_username && (
        <div
          style={{
            background: 'var(--surface)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border)',
            boxShadow: 'var(--shadow-sm)',
            padding: '1.25rem',
            marginBottom: '1.5rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              style={{
                width: 44,
                height: 44,
                borderRadius: '50%',
                background: 'var(--primary-light)',
                color: 'var(--primary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontWeight: 700,
                fontSize: '1rem',
              }}
            >
              🚴
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: '1rem' }}>
                {order.delivery_partner_username}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                Your Assigned Delivery Partner
              </div>
            </div>
          </div>

          <a
            href={`tel:${order.phone}`}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '8px 16px',
              borderRadius: 'var(--radius-pill)',
              border: '1.5px solid var(--primary)',
              color: 'var(--primary)',
              fontWeight: 700,
              fontSize: '0.85rem',
            }}
          >
            <Phone size={14} /> Call Rider
          </a>
        </div>
      )}

      {/* Timeline Events Card */}
      {order.events && order.events.length > 0 && (
        <div
          style={{
            background: 'var(--surface)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border)',
            boxShadow: 'var(--shadow-sm)',
            padding: '1.25rem',
            marginBottom: '1.5rem',
          }}
        >
          <h3 style={{ fontSize: '1.1rem', marginBottom: '1rem' }}>Order Timeline</h3>
          <Stepper status={order.status} orientation="vertical" />
        </div>
      )}

      {/* Collapsible Bill Details */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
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
            <div style={{ fontWeight: 700, fontSize: '0.98rem' }}>Order & Bill Details</div>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
              {order.items?.length || 0} items • Total: ₹{order.total}
            </div>
          </div>
          {billOpen ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
        </button>

        {billOpen && (
          <div style={{ padding: '0 1.25rem 1.25rem', borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginBottom: 12 }}>
              {order.items?.map((it) => (
                <div key={it.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.88rem' }}>
                  <span>{it.quantity}x {it.menu_item_name}</span>
                  <span>₹{(it.price * it.quantity).toFixed(2)}</span>
                </div>
              ))}
            </div>

            <div style={{ height: 1, background: 'var(--border)', margin: '8px 0' }} />

            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.85rem', color: 'var(--muted)' }}>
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
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '1rem', fontWeight: 800, color: 'var(--ink)', marginTop: 4 }}>
                <span>Total Paid</span>
                <span style={{ color: 'var(--primary)' }}>₹{order.total}</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
