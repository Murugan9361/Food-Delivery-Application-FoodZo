import React, { useState, useEffect } from 'react';
import { Heart } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../api';
import RestaurantCard from '../components/RestaurantCard';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';

export default function Favorites() {
  const [favorites, setFavorites] = useState([]);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    api.get('favorites/')
      .then((res) => setFavorites(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleFavoriteToggle = (restaurantId, isFav) => {
    if (!isFav) {
      setFavorites((prev) => prev.filter((r) => r.id !== restaurantId));
    }
  };

  return (
    <div style={{ maxWidth: 960, margin: '0 auto', paddingBottom: '5rem' }}>
      <h1 style={{ fontSize: '1.75rem', marginBottom: '1.5rem', display: 'flex', alignItems: 'center', gap: 10 }}>
        <Heart size={28} color="#E5484D" fill="#E5484D" /> Your Favorite Restaurants
      </h1>

      {loading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1.5rem' }}>
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} height={200} borderRadius="var(--radius-md)" />
          ))}
        </div>
      ) : favorites.length === 0 ? (
        <EmptyState
          icon={Heart}
          title="No favorites saved yet"
          subtitle="Tap the heart icon on any restaurant to save it here for quick access!"
          actionLabel="Explore Restaurants"
          onAction={() => navigate('/')}
        />
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1.5rem' }}>
          {favorites.map((r) => (
            <RestaurantCard
              key={r.id}
              restaurant={{ ...r, is_favorite: true }}
              onFavoriteToggle={handleFavoriteToggle}
            />
          ))}
        </div>
      )}
    </div>
  );
}

