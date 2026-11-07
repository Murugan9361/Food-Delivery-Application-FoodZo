import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Utensils, Coffee, Flame, Pizza, Soup, Salad, IceCream, Apple,
  ChevronRight, ChevronLeft, MapPin, List, Map as MapIcon,
  Sparkles, CheckCircle2
} from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../api';
import RestaurantCard from '../components/RestaurantCard';
import Chip from '../components/ui/Chip';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';
import CustomMap from '../components/map/CustomMap';
import { RestaurantPin, CustomerPin } from '../components/map/CustomMarkers';
import { useAuth } from '../context/AuthContext';
import { useUserLocation } from '../hooks/useUserLocation';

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
  const { location: userCoords } = useUserLocation();

  const [banners, setBanners] = useState([]);
  const [activeBanner, setActiveBanner] = useState(0);
  const [cuisines, setCuisines] = useState([]);
  const [selectedCuisine, setSelectedCuisine] = useState('All');
  const [collections, setCollections] = useState([]);
  const [restaurants, setRestaurants] = useState([]);
  const [recentOrders, setRecentOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(true);

  // View Mode: 'list' | 'map'
  const [viewMode, setViewMode] = useState('list');
  const [selectedMapRestaurant, setSelectedMapRestaurant] = useState(null);

  // Filters & Sorting
  const [vegOnly, setVegOnly] = useState(false);
  const [rating4Plus, setRating4Plus] = useState(false);
  const [fastDelivery, setFastDelivery] = useState(false);
  const [offersOnly, setOffersOnly] = useState(false);
  const [sortBy, setSortBy] = useState('relevance');

  const bannerIntervalRef = useRef(null);

  // Fetch Banners, Cuisines, Collections once
  useEffect(() => {
    api.get('banners/').then(r => setBanners(r.data)).catch(() => {});
    api.get('cuisines/').then(r => setCuisines(r.data)).catch(() => {});
    api.get('collections/').then(r => setCollections(r.data)).catch(() => {});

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

  // Fetch Restaurants when filters or user coordinates change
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

      // Pass user coordinates if available
      if (userCoords?.lat && userCoords?.lng && !userCoords.isDefault) {
        params.set('lat', userCoords.lat);
        params.set('lng', userCoords.lng);
      }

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
        if (filtered.length > 0) setSelectedMapRestaurant(filtered[0]);
      }

      setHasMore(Boolean(res.data.next));
    } catch {
      // ignore
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [selectedCuisine, vegOnly, rating4Plus, fastDelivery, offersOnly, sortBy, userCoords]);

  useEffect(() => {
    setPage(1);
    fetchRestaurants(1, false);
  }, [fetchRestaurants]);

  const loadMore = () => {
    const nextPage = page + 1;
    setPage(nextPage);
    fetchRestaurants(nextPage, true);
  };

  // Auto-scroll bottom carousel to selected restaurant in Map view
  useEffect(() => {
    if (selectedMapRestaurant && viewMode === 'map') {
      const el = document.getElementById(`carousel-rest-${selectedMapRestaurant.id}`);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
      }
    }
  }, [selectedMapRestaurant, viewMode]);

  // Map markers preparation
  const mapCenter = userCoords?.lat && userCoords?.lng
    ? { lat: Number(userCoords.lat), lng: Number(userCoords.lng) }
    : { lat: 13.0418, lng: 80.2341 };

  const mapMarkers = [
    {
      id: 'user-pin',
      lat: mapCenter.lat,
      lng: mapCenter.lng,
      component: <CustomerPin />,
    },
    ...restaurants.map(r => ({
      id: `rest-${r.id}`,
      lat: Number(r.lat),
      lng: Number(r.lng),
      component: (
        <RestaurantPin
          restaurant={r}
          isSelected={selectedMapRestaurant?.id === r.id}
          onClick={() => setSelectedMapRestaurant(r)}
        />
      ),
    })),
  ];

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
                          fontSize: '0.8rem',
                          fontWeight: 700,
                          textTransform: 'uppercase',
                          letterSpacing: 1,
                          opacity: 0.9,
                        }}
                      >
                        Featured Offer
                      </span>
                      <h2 style={{ fontSize: '1.85rem', fontWeight: 800, margin: '6px 0 10px', lineHeight: 1.2 }}>
                        {banner.title}
                      </h2>
                      <p style={{ fontSize: '0.92rem', opacity: 0.95, margin: 0 }}>
                        {banner.subtitle}
                      </p>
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

      {/* 2. Order Again (past orders) */}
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

      {/* 4. Curated Collections Shelf */}
      {collections.length > 0 && (
        <section style={{ marginBottom: '2.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <div>
              <h3 style={{ fontSize: '1.25rem', margin: 0, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Sparkles size={20} color="var(--primary)" /> Curated Collections
              </h3>
              <p style={{ color: 'var(--muted)', fontSize: '0.82rem', margin: '4px 0 0' }}>
                Handcrafted collections to satisfy every craving
              </p>
            </div>
          </div>

          <div
            style={{
              display: 'flex',
              gap: '1rem',
              overflowX: 'auto',
              paddingBottom: '0.5rem',
              scrollbarWidth: 'none',
            }}
          >
            {collections.map(col => (
              <div
                key={col.id}
                onClick={() => {
                  setSelectedCuisine(col.name.includes('Biryani') ? 'Biryani' : 'All');
                  if (col.name.includes('Veg')) setVegOnly(true);
                }}
                style={{
                  width: 240,
                  flexShrink: 0,
                  borderRadius: 'var(--radius-lg)',
                  overflow: 'hidden',
                  position: 'relative',
                  height: 140,
                  boxShadow: 'var(--shadow-md)',
                  cursor: 'pointer',
                  border: '1px solid var(--border)',
                }}
              >
                <img
                  src={col.image || 'https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=600'}
                  alt={col.name}
                  style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                />
                <div
                  style={{
                    position: 'absolute',
                    inset: 0,
                    background: 'linear-gradient(to top, rgba(0,0,0,0.85) 0%, rgba(0,0,0,0.2) 70%)',
                    padding: '1rem',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'flex-end',
                    color: '#fff',
                  }}
                >
                  <div style={{ fontWeight: 800, fontSize: '1rem' }}>{col.name}</div>
                  <div style={{ fontSize: '0.75rem', opacity: 0.9, marginTop: 2 }}>{col.description}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 5. Quick Filters & View Switcher Bar */}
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

          {/* View Toggle & Sort */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            {/* List vs Map Switcher */}
            <div
              style={{
                display: 'flex',
                backgroundColor: 'var(--surface)',
                borderRadius: 'var(--radius-pill)',
                border: '1px solid var(--border)',
                padding: '2px',
              }}
            >
              <button
                type="button"
                onClick={() => setViewMode('list')}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '5px 12px',
                  borderRadius: 'var(--radius-pill)',
                  border: 'none',
                  backgroundColor: viewMode === 'list' ? 'var(--primary)' : 'transparent',
                  color: viewMode === 'list' ? '#fff' : 'var(--muted)',
                  fontWeight: 700,
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                <List size={14} /> List
              </button>
              <button
                type="button"
                onClick={() => setViewMode('map')}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '5px 12px',
                  borderRadius: 'var(--radius-pill)',
                  border: 'none',
                  backgroundColor: viewMode === 'map' ? 'var(--primary)' : 'transparent',
                  color: viewMode === 'map' ? '#fff' : 'var(--muted)',
                  fontWeight: 700,
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                <MapIcon size={14} /> Map
              </button>
            </div>

            {/* Sort Dropdown */}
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
              <option value="distance">Nearest to Me</option>
              <option value="cost_low">Cost: Low to High</option>
              <option value="cost_high">Cost: High to Low</option>
            </select>
          </div>
        </div>
      </section>

      {/* 6. Map View or List View */}
      {viewMode === 'map' ? (
        <section style={{ display: 'flex', flexDirection: 'column', gap: '1rem', position: 'relative' }}>
          <div style={{ height: 460, borderRadius: 'var(--radius-lg)', overflow: 'hidden' }}>
            <CustomMap
              center={
                selectedMapRestaurant
                  ? { lat: Number(selectedMapRestaurant.lat), lng: Number(selectedMapRestaurant.lng) }
                  : mapCenter
              }
              zoom={13}
              markers={mapMarkers}
              useClustering={true}
              height="100%"
            />
          </div>

          {/* Synchronized Bottom Horizontal Restaurant Cards Carousel */}
          <div
            style={{
              display: 'flex',
              gap: '1rem',
              overflowX: 'auto',
              padding: '0.5rem 0',
              scrollSnapType: 'x mandatory',
              scrollbarWidth: 'none',
            }}
          >
            {restaurants.map(r => {
              const isSelected = selectedMapRestaurant?.id === r.id;
              return (
                <div
                  key={r.id}
                  id={`carousel-rest-${r.id}`}
                  onClick={() => setSelectedMapRestaurant(r)}
                  style={{
                    width: 280,
                    flexShrink: 0,
                    scrollSnapAlign: 'start',
                    transform: isSelected ? 'scale(1.02)' : 'scale(1)',
                    transition: 'transform 0.2s ease',
                  }}
                >
                  <RestaurantCard restaurant={r} />
                </div>
              );
            })}
          </div>
        </section>
      ) : (
        <>
          {/* List View Header */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
            <h3 style={{ fontSize: '1.35rem' }}>
              {selectedCuisine !== 'All' ? `${selectedCuisine} Restaurants` : 'Restaurants to explore'}
            </h3>
            <span style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>
              {restaurants.length} places near you
            </span>
          </div>

          {/* Skeletons while loading */}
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
        </>
      )}
    </div>
  );
}
