import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ShoppingBag, Tag, Trash2, ArrowRight, HeartHandshake, CheckCircle2,
  AlertCircle, Sparkles, X
} from 'lucide-react';
import { useCart } from '../context/CartContext';
import { useAuth } from '../context/AuthContext';
import QtyStepper from '../components/ui/QtyStepper';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import api from '../api';
import toast from 'react-hot-toast';

export default function Cart() {
  const { cart, changeQty, clearCart, total } = useCart();
  const { user } = useAuth();
  const navigate = useNavigate();

  // Coupon state
  const [couponCode, setCouponCode] = useState(cart.couponCode || '');
  const [appliedCoupon, setAppliedCoupon] = useState(cart.appliedCoupon || null);
  const [couponLoading, setCouponLoading] = useState(false);
  const [couponsList, setCouponsList] = useState([]);
  const [offersModalOpen, setOffersModalOpen] = useState(false);

  // Tip state (0, 10, 20, 30, custom)
  const [tip, setTip] = useState(cart.tip || 0);

  // Delivery instructions
  const [instructions, setInstructions] = useState(cart.instructions || '');

  // Fetch available coupons (store offers prioritized)
  useEffect(() => {
    if (cart.restaurantId) {
      api.get(`restaurants/${cart.restaurantId}/offers/`)
        .then((res) => setCouponsList(res.data))
        .catch(() => {
          api.get('coupons/').then((res) => setCouponsList(res.data)).catch(() => {});
        });
    } else {
      api.get('coupons/').then((res) => setCouponsList(res.data)).catch(() => {});
    }
  }, [cart.restaurantId]);

  const handleApplyCoupon = async (codeToApply) => {
    const code = (codeToApply || couponCode).trim().toUpperCase();
    if (!code) {
      toast.error('Please enter a coupon code');
      return;
    }
    setCouponLoading(true);
    try {
      const res = await api.post('coupons/validate/', {
        code,
        subtotal: total,
        restaurant_id: cart.restaurantId,
      });
      if (res.data.valid) {
        setAppliedCoupon({
          code: res.data.code,
          discount: res.data.discount,
          description: res.data.description,
        });
        setCouponCode(res.data.code);
        toast.success(`Coupon ${res.data.code} applied! Saved ₹${res.data.discount}`);
        setOffersModalOpen(false);
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || err.response?.data?.message || 'Invalid coupon code');
    } finally {
      setCouponLoading(false);
    }
  };

  const handleRemoveCoupon = () => {
    setAppliedCoupon(null);
    setCouponCode('');
    toast('Coupon removed');
  };

  // Calculations
  const subtotal = total;
  const deliveryFee = subtotal >= 499 ? 0 : 35; // approximate preview before exact GPS distance at checkout
  const tax = Number((subtotal * 0.05).toFixed(2));
  const platformFee = 5;
  const discount = appliedCoupon ? appliedCoupon.discount : 0;
  const grandTotal = Math.max(0, subtotal + deliveryFee + tax + platformFee + tip - discount);

  const amountToFreeDelivery = Math.max(0, 499 - subtotal);

  if (cart.items.length === 0) {
    return (
      <div style={{ maxWidth: 520, margin: '4rem auto', textAlign: 'center', padding: '1rem' }}>
        <div
          style={{
            width: 90,
            height: 90,
            borderRadius: '50%',
            background: 'var(--primary-light)',
            color: 'var(--primary)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 1.5rem',
          }}
        >
          <ShoppingBag size={44} strokeWidth={1.8} />
        </div>
        <h2 style={{ fontSize: '1.5rem', marginBottom: '0.5rem' }}>Your cart is empty</h2>
        <p style={{ color: 'var(--muted)', fontSize: '0.95rem', marginBottom: '2rem' }}>
          Explore top Chennai restaurants and add mouthwatering dishes to your cart.
        </p>
        <Link to="/">
          <Button variant="primary" size="lg">
            Browse Restaurants
          </Button>
        </Link>
      </div>
    );
  }

  const handleProceedToCheckout = () => {
    if (!user) {
      navigate('/login?redirect=checkout');
      return;
    }
    // Store cart addons in session or navigate with state
    navigate('/checkout', {
      state: {
        couponCode: appliedCoupon ? appliedCoupon.code : '',
        discount,
        tip,
        instructions,
      },
    });
  };

  return (
    <div style={{ maxWidth: 720, margin: '0 auto', paddingBottom: '5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
        <div>
          <h1 style={{ fontSize: '1.6rem' }}>Cart Summary</h1>
          <span style={{ fontSize: '0.88rem', color: 'var(--muted)' }}>
            Ordering from <strong>{cart.restaurantName}</strong>
          </span>
        </div>
        <button
          type="button"
          onClick={clearCart}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 4,
            color: 'var(--danger)',
            fontSize: '0.85rem',
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          <Trash2 size={15} /> Clear Cart
        </button>
      </div>

      {/* Free Delivery Callout */}
      {subtotal < 499 ? (
        <div
          style={{
            background: 'var(--primary-light)',
            border: '1px solid rgba(255,107,53,0.3)',
            borderRadius: 'var(--radius-md)',
            padding: '10px 14px',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            marginBottom: '1.5rem',
            fontSize: '0.88rem',
            color: 'var(--primary-dark)',
            fontWeight: 600,
          }}
        >
          <Sparkles size={18} color="var(--primary)" />
          <span>
            Add items worth <strong>₹{amountToFreeDelivery.toFixed(0)}</strong> more to get <strong>FREE DELIVERY</strong>!
          </span>
        </div>
      ) : (
        <div
          style={{
            background: 'var(--success-bg)',
            borderRadius: 'var(--radius-md)',
            padding: '10px 14px',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            marginBottom: '1.5rem',
            fontSize: '0.88rem',
            color: 'var(--success)',
            fontWeight: 600,
          }}
        >
          <CheckCircle2 size={18} />
          <span>Yay! You've unlocked <strong>FREE DELIVERY</strong> on this order!</span>
        </div>
      )}

      {/* Cart Items Card */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          overflow: 'hidden',
          marginBottom: '1.5rem',
        }}
      >
        <div style={{ padding: '0.5rem 1rem' }}>
          {cart.items.map((item, idx) => (
            <div
              key={item.id}
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '1rem 0',
                borderBottom: idx < cart.items.length - 1 ? '1px solid var(--border)' : 'none',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <span className={item.is_veg ? 'veg-badge' : 'nonveg-badge'} />
                <div>
                  <div style={{ fontWeight: 600, fontSize: '0.95rem' }}>{item.name}</div>
                  <div style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>₹{item.price}</div>
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
                <QtyStepper
                  size="sm"
                  quantity={item.qty}
                  onIncrement={() => changeQty(item.id, 1)}
                  onDecrement={() => changeQty(item.id, -1)}
                />
                <strong style={{ minWidth: 60, textAlign: 'right', fontSize: '0.95rem' }}>
                  ₹{(item.price * item.qty).toFixed(2)}
                </strong>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Delivery Instructions */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border)',
          padding: '1rem',
          marginBottom: '1.5rem',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <label style={{ display: 'block', fontWeight: 600, fontSize: '0.88rem', marginBottom: 6 }}>
          📝 Cooking or Delivery Instructions (Optional)
        </label>
        <textarea
          value={instructions}
          onChange={(e) => setInstructions(e.target.value)}
          placeholder="e.g. Leave package at the door, less spicy, extra sambar..."
          rows={2}
          style={{ resize: 'none', fontSize: '0.88rem' }}
        />
      </div>

      {/* Coupons & Offers Section */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border)',
          padding: '1rem',
          marginBottom: '1.5rem',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <span style={{ fontWeight: 700, fontSize: '0.95rem', display: 'flex', alignItems: 'center', gap: 6 }}>
            <Tag size={16} color="var(--primary)" /> Coupons & Offers
          </span>
          <button
            type="button"
            onClick={() => setOffersModalOpen(true)}
            style={{ color: 'var(--primary)', fontWeight: 700, fontSize: '0.85rem', cursor: 'pointer' }}
          >
            View Available Offers →
          </button>
        </div>

        {appliedCoupon ? (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              background: 'var(--success-bg)',
              border: '1px solid var(--success)',
              borderRadius: 'var(--radius-sm)',
              padding: '8px 14px',
            }}
          >
            <div>
              <div style={{ fontWeight: 700, color: 'var(--success)', fontSize: '0.9rem' }}>
                '{appliedCoupon.code}' Applied!
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--success)' }}>
                You save ₹{appliedCoupon.discount.toFixed(2)} on this order
              </div>
            </div>
            <button
              type="button"
              onClick={handleRemoveCoupon}
              style={{ color: 'var(--danger)', fontWeight: 700, fontSize: '0.82rem', cursor: 'pointer' }}
            >
              Remove
            </button>
          </div>
        ) : (
          <div style={{ display: 'flex', gap: 8 }}>
            <input
              type="text"
              value={couponCode}
              onChange={(e) => setCouponCode(e.target.value.toUpperCase())}
              placeholder="Enter coupon code (e.g. WELCOME50)"
              style={{ textTransform: 'uppercase', fontWeight: 600 }}
            />
            <Button
              variant="primary"
              size="sm"
              loading={couponLoading}
              onClick={() => handleApplyCoupon()}
              style={{ flexShrink: 0, padding: '0 20px' }}
            >
              Apply
            </Button>
          </div>
        )}
      </div>

      {/* Delivery Tip Selector */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border)',
          padding: '1rem',
          marginBottom: '1.5rem',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8 }}>
          <HeartHandshake size={18} color="var(--primary)" />
          <span style={{ fontWeight: 700, fontSize: '0.95rem' }}>Tip your Delivery Partner</span>
        </div>
        <p style={{ fontSize: '0.82rem', color: 'var(--muted)', marginBottom: 12 }}>
          100% of your tip goes directly to your delivery partner.
        </p>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {[0, 10, 20, 30, 50].map((amt) => {
            const isSelected = tip === amt;
            return (
              <button
                key={amt}
                type="button"
                onClick={() => setTip(amt)}
                style={{
                  padding: '6px 16px',
                  borderRadius: 'var(--radius-pill)',
                  border: isSelected ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                  background: isSelected ? 'var(--primary-light)' : 'var(--surface)',
                  color: isSelected ? 'var(--primary)' : 'var(--ink)',
                  fontWeight: 700,
                  fontSize: '0.88rem',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                {amt === 0 ? 'Not now' : `₹${amt}`}
              </button>
            );
          })}
        </div>
      </div>

      {/* Bill Breakdown Card */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
          border: '1px solid var(--border)',
          padding: '1.25rem',
          boxShadow: 'var(--shadow-sm)',
          marginBottom: '1.5rem',
        }}
      >
        <h3 style={{ fontSize: '1.05rem', marginBottom: '1rem' }}>Bill Details</h3>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: '0.92rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ color: 'var(--muted)' }}>Item Total</span>
            <span>₹{subtotal.toFixed(2)}</span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ color: 'var(--muted)' }}>Delivery Fee</span>
            <span>{deliveryFee === 0 ? <strong style={{ color: 'var(--success)' }}>FREE</strong> : `₹${deliveryFee.toFixed(2)}`}</span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ color: 'var(--muted)' }}>Taxes (5% GST)</span>
            <span>₹{tax.toFixed(2)}</span>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ color: 'var(--muted)' }}>Platform Fee</span>
            <span>₹{platformFee.toFixed(2)}</span>
          </div>

          {tip > 0 && (
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--muted)' }}>Delivery Partner Tip</span>
              <span>₹{tip.toFixed(2)}</span>
            </div>
          )}

          {discount > 0 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--success)', fontWeight: 600 }}>
              <span>Coupon Discount</span>
              <span>-₹{discount.toFixed(2)}</span>
            </div>
          )}

          <div
            style={{
              height: 1,
              background: 'var(--border)',
              margin: '6px 0',
            }}
          />

          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '1.15rem', fontWeight: 800 }}>
            <span>To Pay</span>
            <span style={{ color: 'var(--primary)' }}>₹{grandTotal.toFixed(2)}</span>
          </div>
        </div>
      </div>

      {/* Checkout Button */}
      <Button
        variant="primary"
        size="lg"
        fullWidth
        onClick={handleProceedToCheckout}
        style={{ fontSize: '1.05rem', fontWeight: 700 }}
      >
        Proceed to Checkout → ₹{grandTotal.toFixed(2)}
      </Button>

      {/* Offers Drawer / Modal */}
      <Modal
        isOpen={offersModalOpen}
        onClose={() => setOffersModalOpen(false)}
        title="Available Offers"
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {couponsList.map((c) => (
            <div
              key={c.code}
              style={{
                border: '1.5px dashed var(--border)',
                borderRadius: 'var(--radius-md)',
                padding: '1rem',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: 12,
              }}
            >
              <div>
                <span
                  style={{
                    display: 'inline-block',
                    padding: '3px 10px',
                    borderRadius: 4,
                    background: 'var(--primary-light)',
                    color: 'var(--primary)',
                    fontWeight: 800,
                    fontSize: '0.85rem',
                    letterSpacing: '0.5px',
                    marginBottom: 4,
                  }}
                >
                  {c.code}
                </span>
                <div style={{ fontSize: '0.85rem', color: 'var(--ink)', fontWeight: 600 }}>
                  {c.description}
                </div>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted)', marginTop: 2 }}>
                  Min order: ₹{c.min_order}
                </div>
              </div>

              <Button
                variant="outline"
                size="sm"
                onClick={() => handleApplyCoupon(c.code)}
                style={{ fontWeight: 700 }}
              >
                Apply
              </Button>
            </div>
          ))}
        </div>
      </Modal>
    </div>
  );
}
