import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, Clock, Tag } from 'lucide-react';
import { motion } from 'framer-motion';
import Rating from './ui/Rating';
import api from '../api';
import { useAuth } from '../context/AuthContext';
import toast from 'react-hot-toast';

export default function RestaurantCard({ restaurant, onFavoriteToggle }) {
  const { user } = useAuth();
  const [isFav, setIsFav] = useState(Boolean(restaurant.is_favorite));

  const handleToggleFav = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!user) {
      toast.error('Please sign in to favorite restaurants');
      return;
    }
    const nextState = !isFav;
    setIsFav(nextState);
    try {
      const res = await api.post(`favorites/${restaurant.id}/toggle/`);
      setIsFav(res.data.is_favorite);
      toast.success(res.data.is_favorite ? 'Added to favorites' : 'Removed from favorites');
      if (onFavoriteToggle) onFavoriteToggle(restaurant.id, res.data.is_favorite);
    } catch {
      setIsFav(!nextState);
      toast.error('Could not update favorites');
    }
  };

  const isClosed = !restaurant.is_open;

  return (
    <Link to={`/restaurant/${restaurant.id}`} style={{ display: 'block', textDecoration: 'none' }}>
      <motion.div
        whileHover={{ y: -5 }}
        transition={{ duration: 0.2 }}
        style={{
          background: 'var(--surface)',
          borderRadius: 'var(--radius-md)',
          overflow: 'hidden',
          border: '1px solid var(--border)',
          boxShadow: 'var(--shadow-sm)',
          opacity: isClosed ? 0.65 : 1,
          position: 'relative',
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          cursor: 'pointer',
        }}
      >
        {/* Image Container with Aspect Ratio */}
        <div style={{ position: 'relative', width: '100%', aspectRatio: '16/10', overflow: 'hidden' }}>
          <img
            src={restaurant.image_url || 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?w=600'}
            alt={restaurant.name}
            loading="lazy"
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              transition: 'transform 0.3s ease',
            }}
            onError={(e) => {
              e.target.style.display = 'none';
            }}
          />

          {/* Dark gradient overlay for text readability */}
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: 'linear-gradient(180deg, rgba(0,0,0,0.3) 0%, transparent 40%, rgba(0,0,0,0.7) 100%)',
            }}
          />

          {/* Offer Ribbon at bottom of image */}
          {restaurant.offer_text && !isClosed && (
            <div
              style={{
                position: 'absolute',
                bottom: 8,
                left: 10,
                color: '#FFFFFF',
                fontWeight: 800,
                fontSize: '0.85rem',
                letterSpacing: '0.2px',
                display: 'flex',
                alignItems: 'center',
                gap: 4,
                textShadow: '0 1px 4px rgba(0,0,0,0.6)',
              }}
            >
              <Tag size={13} fill="#FFFFFF" />
              <span>{restaurant.offer_text}</span>
            </div>
          )}

          {/* Favorite Heart Button */}
          <button
            type="button"
            onClick={handleToggleFav}
            aria-label="Add to favorites"
            style={{
              position: 'absolute',
              top: 10,
              right: 10,
              width: 34,
              height: 34,
              borderRadius: '50%',
              background: 'rgba(255, 255, 255, 0.9)',
              backdropFilter: 'blur(4px)',
              border: 'none',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              boxShadow: '0 2px 6px rgba(0,0,0,0.2)',
            }}
          >
            <Heart
              size={17}
              color={isFav ? '#E5484D' : '#434455'}
              fill={isFav ? '#E5484D' : 'none'}
            />
          </button>

          {/* Closed Pill */}
          {isClosed && (
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: 'rgba(0,0,0,0.5)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#FFFFFF',
                fontWeight: 700,
                fontSize: '0.95rem',
              }}
            >
              Currently Closed
            </div>
          )}
        </div>

        {/* Content Body */}
        <div style={{ padding: '0.9rem 1rem', display: 'flex', flexDirection: 'column', flex: 1 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 6, marginBottom: 4 }}>
            <h4
              style={{
                fontSize: '1.05rem',
                fontWeight: 700,
                color: 'var(--ink)',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
                whiteSpace: 'nowrap',
              }}
            >
              {restaurant.name}
            </h4>
            <Rating value={restaurant.avg_rating} size="sm" />
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.82rem', color: 'var(--muted)', marginBottom: 6 }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: 3, fontWeight: 600 }}>
              <Clock size={13} color="var(--primary)" />
              {restaurant.delivery_time_min} mins
            </span>
            <span>•</span>
            <span>₹{restaurant.price_for_two} for two</span>
          </div>

          <div
            style={{
              fontSize: '0.8rem',
              color: 'var(--muted)',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
              marginTop: 'auto',
            }}
          >
            {restaurant.cuisines || restaurant.cuisine}
          </div>
        </div>
      </motion.div>
    </Link>
  );
}

