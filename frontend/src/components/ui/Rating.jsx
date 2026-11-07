import React from 'react';
import { Star } from 'lucide-react';

export default function Rating({
  value = 4.2,
  count,
  interactive = false,
  onChange,
  size = 'md',
}) {
  if (interactive) {
    return (
      <div style={{ display: 'inline-flex', gap: '6px' }}>
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            type="button"
            onClick={() => onChange && onChange(star)}
            style={{
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              padding: '2px',
              color: star <= value ? 'var(--star)' : 'var(--border)',
              transition: 'transform 0.15s ease',
            }}
            onMouseEnter={(e) => (e.currentTarget.style.transform = 'scale(1.2)')}
            onMouseLeave={(e) => (e.currentTarget.style.transform = 'scale(1)')}
          >
            <Star size={size === 'lg' ? 28 : 22} fill={star <= value ? 'currentColor' : 'none'} />
          </button>
        ))}
      </div>
    );
  }

  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '4px',
        background: value >= 4.0 ? 'var(--success)' : value >= 3.0 ? 'var(--warning)' : 'var(--danger)',
        color: '#FFFFFF',
        borderRadius: '6px',
        padding: size === 'sm' ? '2px 6px' : '3px 8px',
        fontSize: size === 'sm' ? '0.75rem' : '0.85rem',
        fontWeight: 700,
      }}
    >
      <span>{Number(value).toFixed(1)}</span>
      <Star size={size === 'sm' ? 10 : 12} fill="currentColor" stroke="none" />
      {count !== undefined && (
        <span style={{ opacity: 0.85, fontWeight: 400, marginLeft: 2 }}>({count})</span>
      )}
    </div>
  );
}

