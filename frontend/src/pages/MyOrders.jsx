import React, { useState, useEffect, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Clock, RotateCcw, Star, ChevronRight, ShoppingBag, Eye } from 'lucide-react';
import api from '../api';
import Tabs from '../components/ui/Tabs';
import Badge from '../components/ui/Badge';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import Rating from '../components/ui/Rating';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';
import { useCart } from '../context/CartContext';
import toast from 'react-hot-toast';

const STATUS_VARIANTS = {
  PLACED: 'neutral',
  PREPARING: 'warning',
  READY: 'warning',
  OUT_FOR_DELIVERY: 'primary',
  DELIVERED: 'success',
  CANCELLED: 'danger',
};

const ACTIVE_STATUSES = ['PLACED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY'];

export default function MyOrders() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('active');
  const navigate = useNavigate();
  const { addToCart, clearCart } = useCart();

  // Rating Modal state
  const [rateModalOpen, setRateModalOpen] = useState(false);
  const [selectedOrderForRate, setSelectedOrderForRate] = useState(null);
  const [restaurantRating, setRestaurantRating] = useState(5);
  const [riderRating, setRiderRating] = useState(5);
  const [comment, setComment] = useState('');
  const [ratingSubmitting, setRatingSubmitting] = useState(false);

  const fetchOrders = useCallback(async () => {
    try {
      const res = await api.get('orders/');
      setOrders(res.data.results || []);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOrders();
  }, [fetchOrders]);

  const activeOrders = orders.filter((o) => ACTIVE_STATUSES.includes(o.status));
  const pastOrders = orders.filter((o) => !ACTIVE_STATUSES.includes(o.status));

  const displayedOrders = activeTab === 'active' ? activeOrders : pastOrders;

  const handleReorder = async (orderId) => {
    try {
      const res = await api.post(`orders/${orderId}/reorder/`);
      const { restaurant_id, restaurant_name, items } = res.data;
      if (!items || items.length === 0) {
        toast.error('None of the items from this order are currently available');
        return;
      }
      clearCart();
      const mockRest = { id: restaurant_id, name: restaurant_name };
      for (const it of items) {
        addToCart(mockRest, it);
      }
      toast.success(`Items from ${restaurant_name} added to cart!`);
      navigate('/cart');
    } catch {
      toast.error('Could not reorder');
    }
  };

  const openRateModal = (order) => {
    setSelectedOrderForRate(order);
    setRestaurantRating(5);
    setRiderRating(5);
    setComment('');
    setRateModalOpen(true);
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!selectedOrderForRate) return;
    setRatingSubmitting(true);
    try {
      await api.post(`orders/${selectedOrderForRate.id}/review/`, {
        restaurant_rating: restaurantRating,
        rider_rating: riderRating,
        comment,
      });
      toast.success('Thank you for your rating! ⭐');
      setRateModalOpen(false);
      await fetchOrders();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not submit review');
    } finally {
      setRatingSubmitting(false);
    }
  };

  const tabs = [
    { id: 'active', label: 'Active Orders', count: activeOrders.length },
    { id: 'past', label: 'Past Orders', count: pastOrders.length },
  ];

  return (
    <div style={{ maxWidth: 760, margin: '0 auto', paddingBottom: '5rem' }}>
      <h1 style={{ fontSize: '1.75rem', marginBottom: '1.25rem' }}>My Orders</h1>

      <div style={{ marginBottom: '1.5rem' }}>
        <Tabs tabs={tabs} activeTab={activeTab} onChange={setActiveTab} variant="pill" />
      </div>

      {loading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} height={130} borderRadius="var(--radius-md)" />
          ))}
        </div>
      ) : displayedOrders.length === 0 ? (
        <EmptyState
          icon={ShoppingBag}
          title={activeTab === 'active' ? 'No active orders right now' : 'No past orders yet'}
          subtitle={
            activeTab === 'active'
              ? 'When you place an order, live tracking will appear here!'
              : 'Browse our restaurants and enjoy delicious dishes!'
          }
          actionLabel="Find Food"
          onAction={() => navigate('/')}
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {displayedOrders.map((ord) => {
            const isActive = ACTIVE_STATUSES.includes(ord.status);
            const isDelivered = ord.status === 'DELIVERED';
            const hasReview = Boolean(ord.review);

            return (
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
                {/* Header */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                  <div>
                    <h3 style={{ fontSize: '1.1rem', color: 'var(--ink)' }}>{ord.restaurant_name}</h3>
                    <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 2 }}>
                      Order #{ord.id} • {new Date(ord.created_at).toLocaleDateString()} at{' '}
                      {new Date(ord.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                  </div>
                  <Badge variant={STATUS_VARIANTS[ord.status] || 'neutral'}>
                    {ord.status.replace(/_/g, ' ')}
                  </Badge>
                </div>

                {/* Items Summary */}
                <div style={{ fontSize: '0.88rem', color: 'var(--muted)', lineHeight: 1.5 }}>
                  {ord.items?.map((it) => `${it.quantity}x ${it.menu_item_name}`).join(', ')}
                </div>

                {/* Price & Actions Row */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    paddingTop: 10,
                    borderTop: '1px solid var(--border)',
                    flexWrap: 'wrap',
                    gap: 10,
                  }}
                >
                  <strong style={{ fontSize: '1.05rem', color: 'var(--ink)' }}>
                    ₹{ord.total}
                  </strong>

                  <div style={{ display: 'flex', gap: 8 }}>
                    {isActive && (
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => navigate(`/track/${ord.id}`)}
                      >
                        Track Live 📍
                      </Button>
                    )}

                    {isDelivered && !hasReview && (
                      <Button
                        variant="outline"
                        size="sm"
                        icon={Star}
                        onClick={() => openRateModal(ord)}
                      >
                        Rate Order
                      </Button>
                    )}

                    {hasReview && (
                      <div style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: '0.82rem', color: 'var(--muted)', fontWeight: 600 }}>
                        <Star size={14} fill="var(--star)" stroke="none" />
                        <span>Rated {ord.review.restaurant_rating}★</span>
                      </div>
                    )}

                    <Button
                      variant="secondary"
                      size="sm"
                      icon={RotateCcw}
                      onClick={() => handleReorder(ord.id)}
                    >
                      Reorder
                    </Button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Rate Order Modal */}
      <Modal
        isOpen={rateModalOpen}
        onClose={() => setRateModalOpen(false)}
        title="Rate your FoodZo Experience"
      >
        <form onSubmit={handleSubmitReview}>
          <div style={{ marginBottom: '1.5rem', textAlign: 'center' }}>
            <label style={{ display: 'block', fontSize: '0.95rem', fontWeight: 700, marginBottom: 8 }}>
              How was the food from {selectedOrderForRate?.restaurant_name}?
            </label>
            <Rating
              interactive
              value={restaurantRating}
              onChange={setRestaurantRating}
              size="lg"
            />
          </div>

          <div style={{ marginBottom: '1.5rem', textAlign: 'center' }}>
            <label style={{ display: 'block', fontSize: '0.95rem', fontWeight: 700, marginBottom: 8 }}>
              Delivery Partner Rating
            </label>
            <Rating
              interactive
              value={riderRating}
              onChange={setRiderRating}
              size="lg"
            />
          </div>

          <div style={{ marginBottom: '1.5rem' }}>
            <label style={{ display: 'block', fontSize: '0.88rem', fontWeight: 600, marginBottom: 6 }}>
              Write a comment (Optional)
            </label>
            <textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Tell us what you liked about the taste, packaging, or delivery speed..."
              rows={3}
              style={{ resize: 'none' }}
            />
          </div>

          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            <Button variant="outline" onClick={() => setRateModalOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" loading={ratingSubmitting}>
              Submit Review
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
