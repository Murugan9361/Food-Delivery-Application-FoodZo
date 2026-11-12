import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  MapPin, Plus, CreditCard, Smartphone, Banknote, ShieldCheck,
  CheckCircle2, AlertCircle, ArrowLeft, Clock, Wallet as WalletIcon
} from 'lucide-react';
import api from '../api';
import { useCart } from '../context/CartContext';
import AddressPicker from '../components/AddressPicker';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import RazorpayQrModal from '../components/RazorpayQrModal';
import toast from 'react-hot-toast';

export default function Checkout() {
  const { cart, clearCart, total } = useCart();
  const navigate = useNavigate();
  const location = useLocation();

  const couponCode = location.state?.couponCode || '';
  const tip = location.state?.tip || 0;
  const instructions = location.state?.instructions || '';

  // Saved Addresses
  const [addresses, setAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState(null);
  const [phone, setPhone] = useState('9876543210');
  const [loading, setLoading] = useState(false);
  const [walletBalance, setWalletBalance] = useState(0);

  // Scheduling
  const [deliveryTiming, setDeliveryTiming] = useState('NOW'); // 'NOW' | 'SCHEDULE'
  const [scheduleTime, setScheduleTime] = useState('');

  // New Address Modal state
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [newLabel, setNewLabel] = useState('Home');
  const [newAddressText, setNewAddressText] = useState('');
  const [newLandmark, setNewLandmark] = useState('');
  const [newCoords, setNewCoords] = useState({ lat: 13.0418, lng: 80.2341 });

  // Payment method
  const [paymentMethod, setPaymentMethod] = useState('COD');
  const [razorpayModalOpen, setRazorpayModalOpen] = useState(false);

  // Fetch user addresses & wallet
  const loadAddresses = useCallback(async () => {
    try {
      const [addrRes, wallRes] = await Promise.all([
        api.get('addresses/'),
        api.get('wallet/').catch(() => ({ data: { balance: 0 } })),
      ]);
      setAddresses(addrRes.data);
      setWalletBalance(Number(wallRes.data.balance || 0));
      const def = addrRes.data.find((a) => a.is_default) || addrRes.data[0];
      if (def) setSelectedAddressId(def.id);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    loadAddresses();
  }, [loadAddresses]);

  if (cart.items.length === 0) {
    navigate('/cart');
    return null;
  }

  const handleCreateAddress = async (e) => {
    e.preventDefault();
    if (!newAddressText || !newCoords.lat) {
      toast.error('Please select an address location on the map');
      return;
    }
    try {
      const res = await api.post('addresses/', {
        label: newLabel,
        address_line: newAddressText,
        landmark: newLandmark,
        lat: newCoords.lat,
        lng: newCoords.lng,
        is_default: addresses.length === 0,
      });
      toast.success('Address saved!');
      setAddModalOpen(false);
      await loadAddresses();
      setSelectedAddressId(res.data.id);
    } catch {
      toast.error('Could not save address');
    }
  };

  const executePlaceOrder = async () => {
    setLoading(true);
    try {
      const payload = {
        restaurant: cart.restaurantId,
        address_id: selectedAddressId,
        phone,
        coupon_code: couponCode,
        tip,
        payment_method: paymentMethod,
        instructions,
        scheduled_for: deliveryTiming === 'SCHEDULE' ? new Date(scheduleTime).toISOString() : null,
        items: cart.items.map((i) => ({
          menu_item: i.id,
          quantity: i.qty,
          variant_name: i.variant_name || '',
          addons: i.addons || [],
        })),
      };

      const res = await api.post('orders/create/', payload);
      setRazorpayModalOpen(false);
      clearCart();
      toast.success('Order placed successfully! 🎉');
      navigate(`/order-success/${res.data.id}`, { state: { order: res.data } });
    } catch (err) {
      const data = err.response?.data;
      const msg = typeof data === 'object' ? Object.values(data).flat().join(' ') : 'Failed to place order';
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!selectedAddressId) {
      toast.error('Please select or add a delivery address');
      return;
    }
    if (!phone.trim()) {
      toast.error('Please provide a contact phone number');
      return;
    }

    if (deliveryTiming === 'SCHEDULE') {
      if (!scheduleTime) {
        toast.error('Please pick a scheduled delivery time');
        return;
      }
      const schedDate = new Date(scheduleTime);
      const minDate = new Date(Date.now() + 40 * 60 * 1000);
      if (schedDate < minDate) {
        toast.error('Scheduled orders must be set at least 45 minutes in advance');
        return;
      }
    }

    if (paymentMethod === 'WALLET' && walletBalance < total) {
      toast.error(`Insufficient wallet balance (₹${walletBalance.toFixed(2)}). Please choose another payment method or recharge.`);
      return;
    }

    if (paymentMethod === 'UPI') {
      setRazorpayModalOpen(true);
      return;
    }

    await executePlaceOrder();
  };

  const selectedAddr = addresses.find((a) => a.id === selectedAddressId);

  return (
    <div style={{ maxWidth: 860, margin: '0 auto', paddingBottom: '6rem' }}>
      <button
        type="button"
        onClick={() => navigate('/cart')}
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
        <ArrowLeft size={16} /> Back to Cart
      </button>

      <h1 style={{ fontSize: '1.75rem', marginBottom: '1.5rem' }}>Checkout</h1>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '2rem' }}>
        {/* Left Column: Address & Payment */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {/* 1. Address Section */}
          <div
            style={{
              background: 'var(--surface)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              padding: '1.25rem',
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                <MapPin size={18} color="var(--primary)" /> Delivery Address
              </h3>
              <button
                type="button"
                onClick={() => setAddModalOpen(true)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                  color: 'var(--primary)',
                  fontWeight: 700,
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                }}
              >
                <Plus size={15} /> Add New
              </button>
            </div>

            {addresses.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '1.5rem 0' }}>
                <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginBottom: 12 }}>
                  You don't have any saved addresses yet.
                </p>
                <Button variant="outline" size="sm" onClick={() => setAddModalOpen(true)}>
                  Add Delivery Address
                </Button>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {addresses.map((addr) => {
                  const isSelected = selectedAddressId === addr.id;
                  return (
                    <div
                      key={addr.id}
                      onClick={() => setSelectedAddressId(addr.id)}
                      style={{
                        padding: '12px 14px',
                        borderRadius: 'var(--radius-sm)',
                        border: isSelected ? '2px solid var(--primary)' : '1px solid var(--border)',
                        background: isSelected ? 'var(--primary-light)' : 'var(--surface)',
                        cursor: 'pointer',
                        transition: 'all 0.15s ease',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 4 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <strong style={{ fontSize: '0.92rem', color: isSelected ? 'var(--primary-dark)' : 'var(--ink)' }}>
                            {addr.label}
                          </strong>
                          {addr.has_verified_pin && (
                            <span style={{ fontSize: '0.7rem', color: 'var(--success)', backgroundColor: 'rgba(46, 125, 50, 0.1)', padding: '1px 6px', borderRadius: 999, fontWeight: 700 }}>
                              ✓ Verified drop point
                            </span>
                          )}
                        </div>
                        {isSelected && <CheckCircle2 size={16} color="var(--primary)" />}
                      </div>
                      <div style={{ fontSize: '0.82rem', color: 'var(--muted)', lineHeight: 1.4 }}>
                        {addr.address_line}
                        {addr.landmark && ` (Near ${addr.landmark})`}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Contact Phone */}
            <div style={{ marginTop: '1.25rem', paddingTop: '1rem', borderTop: '1px solid var(--border)' }}>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
                Phone Number for Delivery Updates
              </label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="e.g. 9876543210"
                required
              />
            </div>
          </div>

          {/* Delivery Slot Scheduling */}
          <div
            style={{
              background: 'var(--surface)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              padding: '1.25rem',
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <h3 style={{ fontSize: '1.1rem', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
              <Clock size={18} color="var(--primary)" /> Delivery Timing
            </h3>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: deliveryTiming === 'SCHEDULE' ? 12 : 0 }}>
              <div
                onClick={() => setDeliveryTiming('NOW')}
                style={{
                  padding: '12px',
                  borderRadius: 'var(--radius-sm)',
                  border: deliveryTiming === 'NOW' ? '2px solid var(--primary)' : '1px solid var(--border)',
                  background: deliveryTiming === 'NOW' ? 'var(--primary-light)' : 'var(--surface)',
                  cursor: 'pointer',
                  textAlign: 'center',
                }}
              >
                <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>Deliver Now</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>30-35 mins</div>
              </div>

              <div
                onClick={() => setDeliveryTiming('SCHEDULE')}
                style={{
                  padding: '12px',
                  borderRadius: 'var(--radius-sm)',
                  border: deliveryTiming === 'SCHEDULE' ? '2px solid var(--primary)' : '1px solid var(--border)',
                  background: deliveryTiming === 'SCHEDULE' ? 'var(--primary-light)' : 'var(--surface)',
                  cursor: 'pointer',
                  textAlign: 'center',
                }}
              >
                <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>Schedule Later</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>Select time slot</div>
              </div>
            </div>

            {deliveryTiming === 'SCHEDULE' && (
              <div style={{ marginTop: 10 }}>
                <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--muted)', marginBottom: 4 }}>
                  Choose delivery date & time (at least 45 min in advance):
                </label>
                <input
                  type="datetime-local"
                  value={scheduleTime}
                  onChange={(e) => setScheduleTime(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '8px 12px',
                    borderRadius: 'var(--radius-sm)',
                    border: '1px solid var(--border)',
                    backgroundColor: 'var(--bg)',
                    color: 'var(--ink)',
                  }}
                />
              </div>
            )}
          </div>

          {/* 2. Payment Method Selector */}
          <div
            style={{
              background: 'var(--surface)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              padding: '1.25rem',
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <h3 style={{ fontSize: '1.1rem', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 6 }}>
              <CreditCard size={18} color="var(--primary)" /> Payment Method
            </h3>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {[
                {
                  id: 'WALLET',
                  label: `FoodZo Cash Wallet (Balance: ₹${walletBalance.toFixed(2)})`,
                  desc: walletBalance >= total ? '1-click instant payment with FoodZo Cash' : 'Insufficient balance (Recharge in Wallet)',
                  icon: WalletIcon,
                  disabled: walletBalance < total,
                },
                { id: 'COD', label: 'Cash on Delivery (COD)', desc: 'Pay with cash or UPI upon delivery', icon: Banknote },
                {
                  id: 'UPI',
                  label: 'Razorpay UPI / QR Code',
                  desc: 'Scan QR with GPay, PhonePe, Paytm, or pay via razorpay.me/@murugan9348',
                  icon: Smartphone,
                  isRazorpay: true,
                },
                { id: 'CARD', label: 'Debit / Credit Card (Test Mode)', desc: 'Mock card transaction with 1-click test checkout', icon: CreditCard, testMode: true },
              ].map((m) => {
                const isSelected = paymentMethod === m.id;
                const Icon = m.icon;
                return (
                  <div
                    key={m.id}
                    onClick={() => {
                      if (!m.disabled) setPaymentMethod(m.id);
                    }}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '12px 14px',
                      borderRadius: 'var(--radius-sm)',
                      border: isSelected ? '2px solid var(--primary)' : '1px solid var(--border)',
                      background: isSelected ? 'var(--primary-light)' : 'var(--surface)',
                      cursor: m.disabled ? 'not-allowed' : 'pointer',
                      opacity: m.disabled ? 0.6 : 1,
                      transition: 'all 0.15s ease',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                      <div
                        style={{
                          width: 38,
                          height: 38,
                          borderRadius: '50%',
                          background: isSelected ? 'var(--primary)' : 'var(--border)',
                          color: isSelected ? '#FFFFFF' : 'var(--ink)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                        }}
                      >
                        <Icon size={18} />
                      </div>
                      <div>
                        <div style={{ fontWeight: 700, fontSize: '0.92rem' }}>{m.label}</div>
                        <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>{m.desc}</div>
                      </div>
                    </div>

                    {isSelected && <CheckCircle2 size={18} color="var(--primary)" />}
                  </div>
                );
              })}
            </div>

            {paymentMethod === 'UPI' && (
              <div
                style={{
                  marginTop: 14,
                  padding: '14px',
                  borderRadius: 'var(--radius-sm, 8px)',
                  background: 'var(--primary-light, #EFF6FF)',
                  border: '1px solid #93C5FD',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                    <span
                      style={{
                        background: '#0284C7',
                        color: '#FFFFFF',
                        fontSize: '0.72rem',
                        fontWeight: 800,
                        padding: '2px 6px',
                        borderRadius: 4,
                      }}
                    >
                      Razorpay
                    </span>
                    <strong style={{ fontSize: '0.88rem' }}>Scan QR to Pay ₹{total.toFixed(2)}</strong>
                  </div>
                  <button
                    type="button"
                    onClick={() => setRazorpayModalOpen(true)}
                    style={{
                      fontSize: '0.78rem',
                      color: '#0284C7',
                      background: 'none',
                      border: 'none',
                      cursor: 'pointer',
                      fontWeight: 700,
                    }}
                  >
                    Expand QR ↗
                  </button>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
                  <img
                    src="/razorpay-qr.jpg"
                    alt="Murugan Razorpay QR Standee"
                    style={{
                      width: 90,
                      height: 120,
                      borderRadius: 8,
                      border: '1px solid #93C5FD',
                      background: '#FFFFFF',
                      display: 'block',
                      flexShrink: 0,
                      objectFit: 'cover',
                      objectPosition: 'center 38%',
                      boxShadow: '0 4px 10px rgba(0, 0, 0, 0.08)',
                    }}
                    onError={(e) => {
                      e.target.src = `https://api.qrserver.com/v1/create-qr-code/?size=140x140&margin=6&data=${encodeURIComponent('https://razorpay.me/@murugan9348')}`;
                    }}
                  />
                  <div>
                    <div style={{ fontSize: '0.82rem', color: 'var(--ink)', fontWeight: 700 }}>
                      Pay to: Murugan (@murugan9348)
                    </div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 2 }}>
                      Handle: razorpay.me/@murugan9348
                    </div>
                    <div style={{ marginTop: 8, display: 'flex', gap: 6 }}>
                      <a
                        href="https://razorpay.me/@murugan9348"
                        target="_blank"
                        rel="noopener noreferrer"
                        style={{
                          fontSize: '0.75rem',
                          background: '#0284C7',
                          color: '#FFFFFF',
                          padding: '4px 10px',
                          borderRadius: 6,
                          textDecoration: 'none',
                          fontWeight: 700,
                        }}
                      >
                        Open Link ↗
                      </a>
                      <button
                        type="button"
                        onClick={() => setRazorpayModalOpen(true)}
                        style={{
                          fontSize: '0.75rem',
                          background: 'var(--surface)',
                          color: 'var(--ink)',
                          border: '1px solid var(--border)',
                          padding: '4px 10px',
                          borderRadius: 6,
                          cursor: 'pointer',
                          fontWeight: 600,
                        }}
                      >
                        Show Fullscreen QR
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div
              style={{
                marginTop: 12,
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                fontSize: '0.75rem',
                color: 'var(--muted)',
              }}
            >
              <ShieldCheck size={14} color="var(--success)" />
              <span>Safe and secure payments. Test mode endpoints simulate live transactions.</span>
            </div>
          </div>
        </div>

        {/* Right Column: Order Summary & Place Order */}
        <div>
          <div
            style={{
              background: 'var(--surface)',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              padding: '1.25rem',
              boxShadow: 'var(--shadow-sm)',
              position: 'sticky',
              top: 'calc(var(--header-height) + 16px)',
            }}
          >
            <h3 style={{ fontSize: '1.1rem', marginBottom: 12 }}>Order Summary</h3>
            <div style={{ fontSize: '0.85rem', color: 'var(--muted)', marginBottom: 12 }}>
              From <strong>{cart.restaurantName}</strong>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
              {cart.items.map((item) => (
                <div key={item.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.88rem' }}>
                  <span>{item.name} × {item.qty}</span>
                  <span style={{ fontWeight: 600 }}>₹{(item.price * item.qty).toFixed(2)}</span>
                </div>
              ))}
            </div>

            <div style={{ height: 1, background: 'var(--border)', margin: '10px 0' }} />

            {couponCode && (
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', color: 'var(--success)', fontWeight: 600, marginBottom: 6 }}>
                <span>Coupon ({couponCode})</span>
                <span>Active</span>
              </div>
            )}

            {tip > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: 6 }}>
                <span style={{ color: 'var(--muted)' }}>Rider Tip</span>
                <span>₹{tip.toFixed(2)}</span>
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '1.15rem', fontWeight: 800, marginTop: 10, marginBottom: 18 }}>
              <span>Total Payable</span>
              <span style={{ color: 'var(--primary)' }}>₹{total.toFixed(2)}</span>
            </div>

            <Button
              variant="primary"
              size="lg"
              fullWidth
              loading={loading}
              onClick={handlePlaceOrder}
              style={{ fontWeight: 800, letterSpacing: '0.3px' }}
            >
              {loading ? 'Placing Order...' : (paymentMethod === 'UPI' ? `Scan QR & Pay → ₹${total.toFixed(2)}` : `Pay & Place Order → ₹${total.toFixed(2)}`)}
            </Button>
          </div>
        </div>
      </div>

      {/* Add New Address Modal with Map Picker */}
      <Modal
        isOpen={addModalOpen}
        onClose={() => setAddModalOpen(false)}
        title="Add Delivery Address"
        maxWidth="580px"
      >
        <form onSubmit={handleCreateAddress}>
          <div style={{ display: 'flex', gap: 10, marginBottom: '1rem' }}>
            {['Home', 'Work', 'Other'].map((lbl) => (
              <button
                key={lbl}
                type="button"
                onClick={() => setNewLabel(lbl)}
                style={{
                  flex: 1,
                  padding: '8px 12px',
                  borderRadius: 'var(--radius-pill)',
                  border: newLabel === lbl ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                  background: newLabel === lbl ? 'var(--primary-light)' : 'var(--surface)',
                  color: newLabel === lbl ? 'var(--primary)' : 'var(--ink)',
                  fontWeight: 700,
                  fontSize: '0.88rem',
                  cursor: 'pointer',
                }}
              >
                {lbl}
              </button>
            ))}
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <AddressPicker
              onSelect={(loc) => {
                setNewAddressText(loc.address);
                setNewCoords({ lat: loc.lat, lng: loc.lng });
              }}
            />
          </div>

          <div style={{ marginBottom: '1rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              House / Flat / Street Name
            </label>
            <input
              type="text"
              value={newAddressText}
              onChange={(e) => setNewAddressText(e.target.value)}
              placeholder="e.g. Flat 402, Royal Residency, Gandhi Rd"
              required
            />
          </div>

          <div style={{ marginBottom: '1.5rem' }}>
            <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>
              Landmark (Optional)
            </label>
            <input
              type="text"
              value={newLandmark}
              onChange={(e) => setNewLandmark(e.target.value)}
              placeholder="e.g. Near Metro Station / Behind Temple"
            />
          </div>

          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <Button variant="outline" onClick={() => setAddModalOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit">
              Save Address
            </Button>
          </div>
        </form>
      </Modal>

      {/* Razorpay QR Code Payment Modal */}
      <RazorpayQrModal
        isOpen={razorpayModalOpen}
        onClose={() => setRazorpayModalOpen(false)}
        amount={total}
        onPaymentSuccess={executePlaceOrder}
        isSubmitting={loading}
      />
    </div>
  );
}
