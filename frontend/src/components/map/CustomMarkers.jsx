import React from 'react';
import { Bike, Home, Store } from 'lucide-react';

export function RestaurantPin({ restaurant, isSelected, onClick }) {
  return (
    <div
      onClick={onClick}
      style={{
        cursor: 'pointer',
        transform: isSelected ? 'scale(1.15)' : 'scale(1)',
        transition: 'transform 0.2s cubic-bezier(0.175, 0.885, 0.32, 1.275)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        zIndex: isSelected ? 50 : 10,
      }}
    >
      <div
        style={{
          backgroundColor: 'var(--surface)',
          padding: '2px 8px',
          borderRadius: 999,
          boxShadow: 'var(--shadow-md)',
          fontSize: '0.72rem',
          fontWeight: 700,
          color: 'var(--ink)',
          marginBottom: 4,
          whiteSpace: 'nowrap',
          border: isSelected ? '2px solid var(--primary)' : '1px solid var(--border)',
          display: 'flex',
          alignItems: 'center',
          gap: 4,
        }}
      >
        <span>{restaurant.delivery_time_min || 30}m</span>
        {restaurant.avg_rating && (
          <span style={{ color: 'var(--star)', fontSize: '0.7rem' }}>
            ★ {restaurant.avg_rating}
          </span>
        )}
      </div>

      <div
        style={{
          width: 38,
          height: 38,
          borderRadius: '50%',
          backgroundColor: isSelected ? 'var(--primary)' : 'var(--surface)',
          border: '2px solid var(--primary)',
          boxShadow: 'var(--shadow-lg)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          overflow: 'hidden',
        }}
      >
        {restaurant.logo || restaurant.image_url ? (
          <img
            src={restaurant.logo || restaurant.image_url}
            alt={restaurant.name}
            style={{ width: '100%', height: '100%', objectFit: 'cover' }}
          />
        ) : (
          <Store size={20} color={isSelected ? '#fff' : 'var(--primary)'} />
        )}
      </div>

      <div
        style={{
          width: 0,
          height: 0,
          borderLeft: '5px solid transparent',
          borderRight: '5px solid transparent',
          borderTop: '6px solid var(--primary)',
          marginTop: -1,
        }}
      />
    </div>
  );
}

export function CustomerPin() {
  return (
    <div
      style={{
        position: 'relative',
        width: 24,
        height: 24,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <div
        style={{
          position: 'absolute',
          width: 32,
          height: 32,
          borderRadius: '50%',
          backgroundColor: 'rgba(59, 130, 246, 0.25)',
          animation: 'pulse-dot 2s infinite ease-out',
        }}
      />
      <div
        style={{
          width: 16,
          height: 16,
          borderRadius: '50%',
          backgroundColor: '#2563EB',
          border: '3px solid #FFFFFF',
          boxShadow: '0 0 10px rgba(37, 99, 235, 0.6)',
          zIndex: 2,
        }}
      />
      <style>{`
        @keyframes pulse-dot {
          0% { transform: scale(0.6); opacity: 1; }
          100% { transform: scale(1.8); opacity: 0; }
        }
      `}</style>
    </div>
  );
}

export function RiderPin({ heading = 0 }) {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        filter: 'drop-shadow(0 4px 8px rgba(0,0,0,0.25))',
      }}
    >
      <div
        style={{
          width: 42,
          height: 42,
          borderRadius: '50%',
          backgroundColor: 'var(--primary)',
          border: '3px solid #FFFFFF',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#FFFFFF',
          transform: `rotate(${heading}deg)`,
          transition: 'transform 0.4s ease',
        }}
      >
        <Bike size={24} />
      </div>
      <div
        style={{
          width: 0,
          height: 0,
          borderLeft: '6px solid transparent',
          borderRight: '6px solid transparent',
          borderTop: '7px solid #FFFFFF',
          marginTop: -2,
        }}
      />
    </div>
  );
}

export function DestinationPin() {
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
      }}
    >
      <div
        style={{
          width: 36,
          height: 36,
          borderRadius: '50%',
          backgroundColor: 'var(--success)',
          border: '3px solid #FFFFFF',
          boxShadow: 'var(--shadow-md)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: '#FFFFFF',
        }}
      >
        <Home size={18} />
      </div>
      <div
        style={{
          width: 0,
          height: 0,
          borderLeft: '5px solid transparent',
          borderRight: '5px solid transparent',
          borderTop: '6px solid var(--success)',
          marginTop: -1,
        }}
      />
    </div>
  );
}
