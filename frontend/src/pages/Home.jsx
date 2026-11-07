import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Utensils, Coffee, Flame, Pizza, Soup, Salad, IceCream, Apple,
  SlidersHorizontal, ChevronRight, ChevronLeft, RotateCcw, ArrowRight
} from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../api';
import RestaurantCard from '../components/RestaurantCard';
import Chip from '../components/ui/Chip';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';
import { useAuth } from '../context/AuthContext';

const CUISINE_ICONS = {
  All: Utensils,
  'South Indian': Coffee,
  Biryani: Flame,
  Pizza: Pizza,
  'North Indian': Soup,
  Chinese: Salad,
  Desserts: IceCream,
  Healthy: Apple,
};

export default function Home() {
  const { user } = useAuth();
  const [banners, setBanners] = useState([]);
  const [activeBanner, setActiveBanner] = useState(0);
  const [cuisines, setCuisines] = useState([]);
  const [selectedCuisine, setSelectedCuisine] = useState('All');
  const [restaurants, setRestaurants] = useState([]);
  const [recentOrders, setRecentOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);

  // Filters & Sorting
  const [vegOnly, setVegOnly] = useState(false);
  const [rating4Plus, setRating4Plus] = useState(false);
  const [fastDelivery, setFastDelivery] = useState(false);
  const [offersOnly, setOffersOnly] = useState(false);
  const [sortBy, setSortBy] = useState('relevance');

  const bannerIntervalRef = useRef(null);

  // Fetch Banners and Cuisines once
  useEffect(() => {
    api.get('banners/').then(r => setBanners(r.data)).catch(() => {});
    api.get('cuisines/').then(r => setCuisines(r.data)).catch(() => {});

    if (user && user.role === 'CUSTOMER') {
      api.get('orders/?page=1').then(r => {
        setRecentOrders((r.data.results || []).slice(0, 3));
      }).catch(() => {});
    }
  }, [user]);

  // Carousel Auto-play with pause on hover
  const startBannerTimer = useCallback(() => {
    if (bannerIntervalRef.current) clearInterval(bannerIntervalRef.current);
    bannerIntervalRef.current = setInterval(() => {
      setActiveBanner(prev => (banners.length ? (prev + 1) % banners.length : 0));
    }, 4500);
  }, [banners.length]);

  useEffect(() => {
    if (banners.length > 1) startBannerTimer();
    return () => clearInterval(bannerIntervalRef.current);
  }, [banners.length, startBannerTimer]);

  // Fetch Restaurants when filters change
  const fetchRestaurants = useCallback(async (pageNum = 1, append = false) => {
    if (!append) setLoading(true);
    else setLoadingMore(true);

    try {
      const params = new URLSearchParams();
      params.set('page', pageNum);
      if (selectedCuisine && selectedCuisine !== 'All') params.set('cuisine', selectedCuisine);
      if (vegOnly) params.set('veg', '1');
      if (rating4Plus) params.set('rating_gte', '4.0');
      if (offersOnly) params.set('offers', '1');
      if (sortBy) params.set('sort', sortBy);

      const res = await api.get(`restaurants/?${params.toString()}`);
      const newItems = res.data.results || [];

      let filtered = newItems;
      if (fastDelivery) {
        filtered = filtered.filter(r => r.delivery_time_min <= 30);
      }

      if (append) {
        setRestaurants(prev => [...prev, ...filtered]);
      } else {
        setRestaurants(filtered);
      }

      setHasMore(Boolean(res.data.next));
    } catch {
      // ignore
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [selectedCuisine, vegOnly, rating4Plus, fastDelivery, offersOnly, sortBy]);

  useEffect(() => {
    setPage(1);
    fetchRestaurants(1, false);
  }, [fetchRestaurants]);

  const loadMore = () => {
    const nextPage = page + 1;
    setPage(nextPage);
    fetchRestaurants(nextPage, true);
  };

  return (
    <div style={{ paddingBottom: '3rem' }}>
      {/* 1. Hero Banner Carousel */}
      {banners.length > 0 && (
        <section
          style={{ position: 'relative', marginBottom: '2.5rem' }}
          onMouseEnter={() => clearInterval(bannerIntervalRef.current)}
          onMouseLeave={startBannerTimer}
        >
          <div
            style={{
              position: 'relative',
              height: 220,
              borderRadius: 'var(--radius-lg)',
              overflow: 'hidden',
              boxShadow: 'var(--shadow-md)',
            }}
          >
            <AnimatePresence mode="wait">
              {banners.map((banner, idx) => {
                if (idx !== activeBanner) return null;
                return (
                  <motion.div
                    key={banner.id}
                    initial={{ opacity: 0, x: 20 }}
                    animate={{ opacity: 1, x: 0 }}
                    exit={{ opacity: 0, x: -20 }}
                    transition={{ duration: 0.4 }}
                    style={{
                      position: 'absolute',
                      inset: 0,
                      background: banner.bg_gradient,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '2rem 3rem',
                      color: '#FFFFFF',
                    }}
                  >
                    <div style={{ maxWidth: 440, zIndex: 2 }}>
                      <span
                        style={{
                          display: 'inline-block',
                          padding: '3px 10px',
                          borderRadius: 999,
                          background: 'rgba(255,255,255,0.25)',
                          backdropFilter: 'blur(4px)',
                          fontSize: '0.75rem',
                          fontWeight: 700,
                          marginBottom: '0.75rem',
                          letterSpacing: '0.5px',
                        }}
                      >
                        SPECIAL OFFER
                      </span>
                      <h2 style={{ fontSize: '1.8rem', fontWeight: 800, color: '#FFFFFF', lineHeight: 1.2, marginBottom: '0.5rem' }}>
                        {banner.title}
                      </h2>
                      <p style={{ opacity: 0.9, fontSize: '0.95rem', marginBottom: '1.25rem' }}>
                        {banner.subtitle}
                      </p>
                      <Link
                        to="/offers"
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 6,
                          padding: '8px 18px',
                          borderRadius: 'var(--radius-pill)',
                          background: '#FFFFFF',
                          color: 'var(--ink)',
                          fontWeight: 700,
                          fontSize: '0.88rem',
                          boxShadow: '0 4px 12px rgba(0,0,0,0.15)',
                        }}
                      >
                        Claim Offer <ArrowRight size={14} />
                      </Link>
                    </div>

                    <div style={{ width: 240, height: 180, display: 'none' }} className="carousel-img-wrap">
                      <img
                        src={banner.image}
                        alt={banner.title}
                        style={{ width: '100%', height: '100%', objectFit: 'cover', borderRadius: 'var(--radius-md)' }}
                      />
                    </div>
                  </motion.div>
                );
              })}
            </AnimatePresence>
          </div>

          {/* Dots Indicator */}
          <div style={{ display: 'flex', justifyContent: 'center', gap: 6, marginTop: 12 }}>
            {banners.map((_, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setActiveBanner(idx)}
                style={{
                  width: idx === activeBanner ? 24 : 8,
                  height: 8,
                  borderRadius: 999,
                  background: idx === activeBanner ? 'var(--primary)' : 'var(--border)',
                  border: 'none',
                  cursor: 'pointer',
                  transition: 'all 0.25s ease',
                }}
              />
            ))}
          </div>
        </section>
      )}

      {/* 2. Order Again (for logged-in customers with past orders) */}
      {recentOrders.length > 0 && (
        <section style={{ marginBottom: '2.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <h3 style={{ fontSize: '1.25rem' }}>Order Again</h3>
            <Link to="/orders" style={{ fontSize: '0.85rem', color: 'var(--primary)', fontWeight: 600 }}>
              View all orders →
            </Link>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem' }}>
            {recentOrders.map(ord => (
              <div
                key={ord.id}
                style={{
                  background: 'var(--surface)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius-md)',
                  padding: '1rem',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <div>
                  <div style={{ fontWeight: 700, fontSize: '0.95rem' }}>{ord.restaurant_name}</div>
                  <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
                    {ord.items?.length || 1} items • ₹{ord.total}
                  </div>
                </div>
                <Link
                  to={`/track/${ord.id}`}
                  style={{
                    padding: '6px 14px',
                    borderRadius: 'var(--radius-pill)',
                    background: 'var(--primary-light)',
                    color: 'var(--primary)',
                    fontWeight: 700,
                    fontSize: '0.82rem',
                  }}
                >
                  View
                </Link>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 3. "What's on your mind?" Cuisine Chips */}
      <section style={{ marginBottom: '2.5rem' }}>
        <h3 style={{ fontSize: '1.25rem', marginBottom: '1rem' }}>What's on your mind?</h3>
        <div
          style={{
            display: 'flex',
            gap: '12px',
            overflowX: 'auto',
            paddingBottom: '8px',
            scrollbarWidth: 'none',
          }}
        >
          {cuisines.map(c => {
            const IconComponent = CUISINE_ICONS[c.name] || Utensils;
            const isSelected = selectedCuisine === c.name;
            return (
              <Chip
                key={c.name}
                label={c.name}
                icon={IconComponent}
                active={isSelected}
                onClick={() => setSelectedCuisine(isSelected && c.name !== 'All' ? 'All' : c.name)}
              />
            );
          })}
        </div>
      </section>

      {/* 4. Quick Filters & Sort Bar */}
      <section style={{ marginBottom: '1.75rem' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '12px',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <Chip
              label="Pure Veg"
              active={vegOnly}
              onClick={() => setVegOnly(!vegOnly)}
            />
            <Chip
              label="Rating 4.0+"
              active={rating4Plus}
              onClick={() => setRating4Plus(!rating4Plus)}
            />
            <Chip
              label="Fast Delivery (< 30 min)"
              active={fastDelivery}
              onClick={() => setFastDelivery(!fastDelivery)}
            />
            <Chip
              label="Great Offers"
              active={offersOnly}
              onClick={() => setOffersOnly(!offersOnly)}
            />
          </div>

          {/* Sort Dropdown */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--muted)', fontWeight: 600 }}>Sort by:</span>
            <select
              value={sortBy}
              onChange={e => setSortBy(e.target.value)}
              style={{
                width: 'auto',
                padding: '6px 14px',
                borderRadius: 'var(--radius-pill)',
                fontSize: '0.85rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <option value="relevance">Relevance</option>
              <option value="rating">Rating: High to Low</option>
              <option value="delivery_time">Fast Delivery</option>
              <option value="cost_low">Cost: Low to High</option>
              <option value="cost_high">Cost: High to Low</option>
            </select>
          </div>
        </div>
      </section>

      {/* 5. Restaurant Grid Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
        <h3 style={{ fontSize: '1.35rem' }}>
          {selectedCuisine !== 'All' ? `${selectedCuisine} Restaurants` : 'Restaurants to explore'}
        </h3>
        <span style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
          {restaurants.length} places near you
        </span>
      </div>

      {/* Skeletons while initial loading */}
      {loading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1.5rem' }}>
          {[1, 2, 3, 4, 5, 6].map(i => (
            <div key={i} style={{ borderRadius: 'var(--radius-md)', border: '1px solid var(--border)', overflow: 'hidden' }}>
              <Skeleton height={170} borderRadius="0" />
              <div style={{ padding: '1rem' }}>
                <Skeleton height={20} width="70%" style={{ marginBottom: 8 }} />
                <Skeleton height={14} width="40%" style={{ marginBottom: 12 }} />
                <Skeleton height={12} width="90%" />
              </div>
            </div>
          ))}
        </div>
      ) : restaurants.length === 0 ? (
        <EmptyState
          title="No restaurants match your filters"
          subtitle="Try resetting pure veg, rating, or cuisine filters to see more delicious options."
          actionLabel="Reset all filters"
          onAction={() => {
            setSelectedCuisine('All');
            setVegOnly(false);
            setRating4Plus(false);
            setFastDelivery(false);
            setOffersOnly(false);
            setSortBy('relevance');
          }}
        />
      ) : (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1.5rem' }}>
            {restaurants.map(r => (
              <RestaurantCard key={r.id} restaurant={r} />
            ))}
          </div>

          {/* Load More Button */}
          {hasMore && (
            <div style={{ textAlign: 'center', marginTop: '2.5rem' }}>
              <button
                type="button"
                onClick={loadMore}
                disabled={loadingMore}
                style={{
                  padding: '10px 28px',
                  borderRadius: 'var(--radius-pill)',
                  border: '1.5px solid var(--primary)',
                  background: 'var(--surface)',
                  color: 'var(--primary)',
                  fontWeight: 700,
                  fontSize: '0.95rem',
                  cursor: loadingMore ? 'not-allowed' : 'pointer',
                  boxShadow: 'var(--shadow-sm)',
                }}
              >
                {loadingMore ? 'Loading more places...' : 'Show more restaurants ↓'}
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
