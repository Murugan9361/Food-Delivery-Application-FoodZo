import React, { useState, useEffect, useRef, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Clock, Heart, Share2, Search, Star, ShoppingBag, ArrowLeft,
  ChevronDown, Tag, AlertTriangle
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import api from '../api';
import { useCart } from '../context/CartContext';
import { useAuth } from '../context/AuthContext';
import QtyStepper from '../components/ui/QtyStepper';
import Rating from '../components/ui/Rating';
import Toggle from '../components/ui/Toggle';
import Skeleton from '../components/ui/Skeleton';
import Modal from '../components/ui/Modal';
import Button from '../components/ui/Button';
import DishCustomizationSheet from '../components/DishCustomizationSheet';
import toast from 'react-hot-toast';

export default function RestaurantPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { cart, addToCart, changeQty, clearCart, total, itemCount } = useCart();

  const [restaurant, setRestaurant] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [isFav, setIsFav] = useState(false);

  // Menu filters
  const [vegOnly, setVegOnly] = useState(false);
  const [menuSearch, setMenuSearch] = useState('');
  const [activeCategory, setActiveCategory] = useState('');

  // Cart Reset Modal
  const [pendingItem, setPendingItem] = useState(null);
  const [resetModalOpen, setResetModalOpen] = useState(false);
  const [customizingDish, setCustomizingDish] = useState(null);

  const categoryRefs = useRef({});

  useEffect(() => {
    setLoading(true);
    api.get(`restaurants/${id}/`)
      .then((res) => {
        setRestaurant(res.data);
        setIsFav(Boolean(res.data.is_favorite));
        if (res.data.categories?.length > 0) {
          setActiveCategory(res.data.categories[0].category);
        }
      })
      .catch(() => setError('Restaurant not found'))
      .finally(() => setLoading(false));
  }, [id]);

  const handleToggleFav = async () => {
    if (!user) {
      toast.error('Please sign in to favorite restaurants');
      return;
    }
    const nextState = !isFav;
    setIsFav(nextState);
    try {
      const res = await api.post(`favorites/${id}/toggle/`);
      setIsFav(res.data.is_favorite);
      toast.success(res.data.is_favorite ? 'Added to favorites' : 'Removed from favorites');
    } catch {
      setIsFav(!nextState);
    }
  };

  const handleShare = () => {
    if (navigator.share) {
      navigator.share({
        title: restaurant?.name,
        text: `Order from ${restaurant?.name} on FoodZo!`,
        url: window.location.href,
      }).catch(() => {});
    } else {
      navigator.clipboard.writeText(window.location.href);
      toast.success('Link copied to clipboard!');
    }
  };

  const getItemQty = (itemId) => {
    const item = cart.items.find((i) => i.id === itemId);
    return item ? item.qty : 0;
  };

  const handleAddItem = (item) => {
    if (cart.restaurantId && cart.restaurantId !== restaurant.id && cart.items.length > 0) {
      setPendingItem(item);
      setResetModalOpen(true);
      return;
    }
    if ((item.variants && item.variants.length > 0) || (item.addon_groups && item.addon_groups.length > 0)) {
      setCustomizingDish(item);
      return;
    }
    addToCart(restaurant, item);
  };

  const confirmResetAndAdd = () => {
    clearCart();
    if (pendingItem) {
      if ((pendingItem.variants && pendingItem.variants.length > 0) || (pendingItem.addon_groups && pendingItem.addon_groups.length > 0)) {
        setCustomizingDish(pendingItem);
      } else {
        addToCart(restaurant, pendingItem);
      }
      setPendingItem(null);
    }
    setResetModalOpen(false);
  };

  const scrollToCategory = (catName) => {
    setActiveCategory(catName);
    const el = categoryRefs.current[catName];
    if (el) {
      const offset = 140; // account for sticky header & tabs
      const bodyRect = document.body.getBoundingClientRect().top;
      const elementRect = el.getBoundingClientRect().top;
      const elementPosition = elementRect - bodyRect;
      const offsetPosition = elementPosition - offset;
      window.scrollTo({ top: offsetPosition, behavior: 'smooth' });
    }
  };

  // Filter menu items by search and veg
  const filteredCategories = useMemo(() => {
    if (!restaurant?.categories) return [];
    return restaurant.categories
      .map((cat) => {
        let items = cat.items;
        if (vegOnly) items = items.filter((i) => i.is_veg);
        if (menuSearch.trim()) {
          const q = menuSearch.toLowerCase();
          items = items.filter(
            (i) => i.name.toLowerCase().includes(q) || (i.description && i.description.toLowerCase().includes(q))
          );
        }
        return { category: cat.category, items };
      })
      .filter((cat) => cat.items.length > 0);
  }, [restaurant, vegOnly, menuSearch]);

  if (loading) {
    return (
      <div style={{ maxWidth: 840, margin: '0 auto', padding: '1rem' }}>
        <Skeleton height={200} borderRadius="var(--radius-lg)" style={{ marginBottom: '1.5rem' }} />
        <Skeleton height={30} width="50%" style={{ marginBottom: '1rem' }} />
        <Skeleton height={20} width="30%" style={{ marginBottom: '2rem' }} />
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} height={100} borderRadius="var(--radius-md)" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !restaurant) {
    return (
      <div style={{ textAlign: 'center', padding: '4rem 1rem' }}>
        <h3>Restaurant not found</h3>
        <Button variant="primary" style={{ marginTop: '1rem' }} onClick={() => navigate('/')}>
          Back to Home
        </Button>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 840, margin: '0 auto', paddingBottom: '7rem' }}>
      {/* 1. Hero Card */}
      <div
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          overflow: 'hidden',
          marginBottom: '1.5rem',
        }}
      >
        <div style={{ position: 'relative', height: 200, overflow: 'hidden' }}>
          <img
            src={restaurant.banner_url || restaurant.image_url || 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=1000'}
            alt={restaurant.name}
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
          />
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: 'linear-gradient(180deg, rgba(0,0,0,0.4) 0%, rgba(0,0,0,0.7) 100%)',
            }}
          />
          <div style={{ position: 'absolute', top: 14, left: 14 }}>
            <button
              type="button"
              onClick={() => navigate('/')}
              style={{
                width: 36,
                height: 36,
                borderRadius: '50%',
                background: 'rgba(255,255,255,0.9)',
                border: 'none',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              <ArrowLeft size={18} color="var(--ink)" />
            </button>
          </div>
          <div style={{ position: 'absolute', top: 14, right: 14, display: 'flex', gap: 8 }}>
            <button
              type="button"
              onClick={handleToggleFav}
              style={{
                width: 36,
                height: 36,
                borderRadius: '50%',
                background: 'rgba(255,255,255,0.9)',
                border: 'none',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              <Heart size={18} color={isFav ? '#E5484D' : '#1C1C28'} fill={isFav ? '#E5484D' : 'none'} />
            </button>
            <button
              type="button"
              onClick={handleShare}
              style={{
                width: 36,
                height: 36,
                borderRadius: '50%',
                background: 'rgba(255,255,255,0.9)',
                border: 'none',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              <Share2 size={18} color="#1C1C28" />
            </button>
          </div>

          {/* Title on Banner */}
          <div style={{ position: 'absolute', bottom: 16, left: 20, right: 20, color: '#FFFFFF' }}>
            <h1 style={{ fontSize: '1.75rem', fontWeight: 800, color: '#FFFFFF', marginBottom: 4 }}>
              {restaurant.name}
            </h1>
            <p style={{ fontSize: '0.88rem', opacity: 0.9 }}>{restaurant.cuisines || restaurant.cuisine}</p>
          </div>
        </div>

        {/* Info Strip */}
        <div style={{ padding: '1rem 1.25rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16, fontSize: '0.88rem' }}>
            <Rating value={restaurant.avg_rating} count={restaurant.rating_count} />
            <span style={{ display: 'flex', alignItems: 'center', gap: 4, fontWeight: 600 }}>
              <Clock size={15} color="var(--primary)" /> {restaurant.delivery_time_min} mins
            </span>
            <span style={{ color: 'var(--muted)' }}>₹{restaurant.price_for_two} for two</span>
          </div>

          {restaurant.offer_text && (
            <div
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '4px 10px',
                borderRadius: 'var(--radius-pill)',
                background: 'var(--primary-light)',
                color: 'var(--primary)',
                fontWeight: 700,
                fontSize: '0.8rem',
              }}
            >
              <Tag size={13} /> {restaurant.offer_text}
            </div>
          )}
        </div>
      </div>

      {/* 2. Menu Search & Filters */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          marginBottom: '1.25rem',
          flexWrap: 'wrap',
        }}
      >
        <div
          style={{
            flex: 1,
            minWidth: 220,
            display: 'flex',
            alignItems: 'center',
            background: 'var(--surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-pill)',
            padding: '4px 14px',
          }}
        >
          <Search size={16} color="var(--muted)" style={{ marginRight: 8 }} />
          <input
            type="text"
            value={menuSearch}
            onChange={(e) => setMenuSearch(e.target.value)}
            placeholder="Search within this menu..."
            style={{
              border: 'none',
              outline: 'none',
              fontSize: '0.88rem',
              padding: '6px 0',
              background: 'transparent',
              boxShadow: 'none',
            }}
          />
        </div>

        <Toggle
          id="veg-only-toggle"
          checked={vegOnly}
          onChange={setVegOnly}
          label="Veg Only"
        />
      </div>

      {/* 3. Sticky Category Bar */}
      {filteredCategories.length > 1 && (
        <div
          style={{
            position: 'sticky',
            top: 'var(--header-height)',
            zIndex: 30,
            background: 'var(--surface)',
            borderBottom: '1px solid var(--border)',
            padding: '8px 0',
            display: 'flex',
            gap: 8,
            overflowX: 'auto',
            marginBottom: '1.5rem',
            scrollbarWidth: 'none',
          }}
        >
          {filteredCategories.map((cat) => {
            const isActive = activeCategory === cat.category;
            return (
              <button
                key={cat.category}
                type="button"
                onClick={() => scrollToCategory(cat.category)}
                style={{
                  padding: '6px 14px',
                  borderRadius: 'var(--radius-pill)',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                  whiteSpace: 'nowrap',
                  cursor: 'pointer',
                  background: isActive ? 'var(--primary)' : 'var(--bg)',
                  color: isActive ? '#FFFFFF' : 'var(--ink)',
                  border: '1px solid ' + (isActive ? 'var(--primary)' : 'var(--border)'),
                  transition: 'all 0.15s ease',
                }}
              >
                {cat.category} ({cat.items.length})
              </button>
            );
          })}
        </div>
      )}

      {/* 4. Categorized Dishes List */}
      {filteredCategories.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '3rem 1rem', background: 'var(--surface)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
          <ShoppingBag size={40} style={{ color: 'var(--muted)', margin: '0 auto 1rem', opacity: 0.6 }} />
          <h3 style={{ fontSize: '1.2rem', fontWeight: 700, margin: '0 0 0.5rem' }}>No Menu Dishes Available</h3>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: 0 }}>
            {menuSearch ? 'No dishes match your search query.' : 'This restaurant is setting up its kitchen menu. Please check back shortly.'}
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
        {filteredCategories.map((cat) => (
          <div key={cat.category} ref={(el) => (categoryRefs.current[cat.category] = el)}>
            <h3
              style={{
                fontSize: '1.25rem',
                fontWeight: 700,
                color: 'var(--ink)',
                marginBottom: '1rem',
                borderLeft: '4px solid var(--primary)',
                paddingLeft: 10,
              }}
            >
              {cat.category} ({cat.items.length})
            </h3>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {cat.items.map((item) => {
                const qty = getItemQty(item.id);
                return (
                  <div
                    key={item.id}
                    style={{
                      background: 'var(--surface)',
                      borderRadius: 'var(--radius-md)',
                      border: '1px solid var(--border)',
                      padding: '1rem',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 16,
                      boxShadow: 'var(--shadow-sm)',
                    }}
                  >
                    <div style={{ flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                        <span className={item.is_veg ? 'veg-badge' : 'nonveg-badge'} />
                        {item.is_bestseller && (
                          <span
                            style={{
                              fontSize: '0.68rem',
                              fontWeight: 800,
                              color: '#B45309',
                              background: 'var(--warning-bg)',
                              padding: '2px 6px',
                              borderRadius: 4,
                            }}
                          >
                            ⭐ BESTSELLER
                          </span>
                        )}
                      </div>
                      <div style={{ fontWeight: 700, fontSize: '1rem', color: 'var(--ink)', marginBottom: 2 }}>
                        {item.name}
                      </div>
                      <div style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--ink)', marginBottom: 6 }}>
                        ₹{item.price}
                      </div>
                      {item.description && (
                        <p style={{ fontSize: '0.82rem', color: 'var(--muted)', lineHeight: 1.4, maxWidth: 440 }}>
                          {item.description}
                        </p>
                      )}
                    </div>

                    {/* Dish Image + Add Button Container */}
                    <div style={{ position: 'relative', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                      {item.image_url && (
                        <img
                          src={item.image_url}
                          alt={item.name}
                          style={{
                            width: 100,
                            height: 90,
                            borderRadius: 'var(--radius-md)',
                            objectFit: 'cover',
                            marginBottom: qty > 0 ? 0 : 6,
                          }}
                          onError={(e) => (e.target.style.display = 'none')}
                        />
                      )}
                      <div>
                        {qty === 0 ? (
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleAddItem(item)}
                            style={{
                              fontWeight: 800,
                              padding: '6px 20px',
                              border: '1.5px solid var(--primary)',
                              boxShadow: 'var(--shadow-sm)',
                            }}
                          >
                            ADD +
                          </Button>
                        ) : (
                          <QtyStepper
                            quantity={qty}
                            onIncrement={() => addToCart(restaurant, item)}
                            onDecrement={() => changeQty(item.id, -1)}
                          />
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
      )}

      {/* 5. Reviews Section */}
      {restaurant.reviews && restaurant.reviews.length > 0 && (
        <section style={{ marginTop: '3.5rem', borderTop: '1px solid var(--border)', paddingTop: '2rem' }}>
          <h3 style={{ fontSize: '1.3rem', marginBottom: '1rem' }}>Customer Reviews & Ratings</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {restaurant.reviews.map((rev) => (
              <div
                key={rev.id}
                style={{
                  background: 'var(--surface)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-md)',
                  padding: '1rem',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <div style={{ fontWeight: 700 }}>{rev.user_name}</div>
                  <Rating value={rev.restaurant_rating} size="sm" />
                </div>
                <p style={{ fontSize: '0.88rem', color: 'var(--muted)', lineHeight: 1.5 }}>
                  "{rev.comment}"
                </p>
                <div style={{ fontSize: '0.75rem', color: 'var(--muted-light)', marginTop: 6 }}>
                  {new Date(rev.created_at).toLocaleDateString()}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 6. Floating Cart Bar at Bottom */}
      <AnimatePresence>
        {itemCount > 0 && (
          <motion.div
            initial={{ y: 80, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: 80, opacity: 0 }}
            style={{
              position: 'fixed',
              bottom: 'calc(var(--bottom-nav-height) + 12px)',
              left: 16,
              right: 16,
              maxWidth: 720,
              margin: '0 auto',
              zIndex: 40,
            }}
          >
            <div
              onClick={() => navigate('/cart')}
              style={{
                background: 'var(--primary)',
                color: '#FFFFFF',
                borderRadius: 'var(--radius-pill)',
                padding: '12px 22px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                boxShadow: '0 8px 24px var(--primary-glow)',
                cursor: 'pointer',
              }}
            >
              <div>
                <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>
                  {itemCount} {itemCount === 1 ? 'item' : 'items'}
                </span>
                <span style={{ margin: '0 8px', opacity: 0.6 }}>|</span>
                <span style={{ fontWeight: 800, fontSize: '1rem' }}>₹{total.toFixed(2)}</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 700, fontSize: '0.95rem' }}>
                <ShoppingBag size={18} /> View Cart →
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 7. Reset Cart Confirmation Modal */}
      <Modal
        isOpen={resetModalOpen}
        onClose={() => setResetModalOpen(false)}
        title="Start a new cart?"
      >
        <div style={{ textAlign: 'center', padding: '1rem 0' }}>
          <div
            style={{
              width: 54,
              height: 54,
              borderRadius: '50%',
              background: 'var(--warning-bg)',
              color: 'var(--warning)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 1rem',
            }}
          >
            <AlertTriangle size={28} />
          </div>
          <p style={{ color: 'var(--ink)', fontSize: '0.95rem', lineHeight: 1.5, marginBottom: '1.5rem' }}>
            Your cart already contains dishes from <strong>{cart.restaurantName}</strong>.
            Would you like to reset your cart and add items from <strong>{restaurant.name}</strong> instead?
          </p>
          <div style={{ display: 'flex', gap: 10, justifyContent: 'center' }}>
            <Button variant="outline" onClick={() => setResetModalOpen(false)}>
              No, keep current
            </Button>
            <Button variant="primary" onClick={confirmResetAndAdd}>
              Yes, start fresh
            </Button>
          </div>
        </div>
      </Modal>
      {/* 8. Dish Customization Sheet */}
      <DishCustomizationSheet
        isOpen={Boolean(customizingDish)}
        onClose={() => setCustomizingDish(null)}
        dish={customizingDish}
        onAddToCart={(customizedItem) => {
          addToCart(restaurant, customizedItem);
          toast.success(`Added ${customizedItem.name} to cart`);
        }}
      />
    </div>
  );
}
