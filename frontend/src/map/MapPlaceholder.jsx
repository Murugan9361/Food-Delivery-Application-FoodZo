import React from 'react';
import { AlertTriangle, MapPin } from 'lucide-react';

/**
 * Friendly Map Placeholder Component
 * Rendered when key is missing, loading, or an error occurs so the app never crashes.
 */
export default function MapPlaceholder({
  height = '320px',
  error,
  isLoading,
  title,
  subtitle,
  children,
}) {
  if (isLoading) {
    return (
      <div
        style={{
          width: '100%',
          height,
          backgroundColor: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--border)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '0.75rem',
          color: 'var(--muted)',
        }}
      >
        <div
          style={{
            width: 28,
            height: 28,
            border: '3px solid var(--border)',
            borderTopColor: 'var(--primary)',
            borderRadius: '50%',
            animation: 'spin 0.8s linear infinite',
          }}
        />
        <span style={{ fontSize: '0.9rem' }}>Loading Google Maps…</span>
      </div>
    );
  }

  if (error) {
    return (
      <div
        style={{
          width: '100%',
          minHeight: height,
          backgroundColor: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          border: '1px dashed var(--danger)',
          padding: '1.5rem',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          textAlign: 'center',
          gap: '0.75rem',
        }}
      >
        <div
          style={{
            width: 44,
            height: 44,
            borderRadius: '50%',
            backgroundColor: 'rgba(229, 72, 77, 0.12)',
            color: 'var(--danger)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <AlertTriangle size={22} />
        </div>

        <div>
          <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: 'var(--ink)' }}>
            {error.title || 'Map Unavailable'}
          </h4>
          <p style={{ margin: '0.25rem 0 0', fontSize: '0.82rem', color: 'var(--muted)', maxWidth: 440 }}>
            {error.description || 'Could not display live interactive map.'}
          </p>
        </div>

        {error.action && (
          <div
            style={{
              padding: '0.65rem 0.9rem',
              backgroundColor: 'var(--bg)',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.78rem',
              color: 'var(--ink)',
              maxWidth: 480,
              border: '1px solid var(--border)',
              marginTop: '0.25rem',
            }}
          >
            <strong>Fix: </strong>{error.action}
          </div>
        )}

        {children}
      </div>
    );
  }

  return (
    <div
      style={{
        width: '100%',
        height,
        backgroundColor: 'var(--surface)',
        borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--border)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1.5rem',
        textAlign: 'center',
        gap: '0.5rem',
      }}
    >
      <MapPin size={28} style={{ color: 'var(--primary)', opacity: 0.8 }} />
      <div style={{ fontWeight: 600, fontSize: '0.95rem' }}>{title || 'Map Preview'}</div>
      {subtitle && <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>{subtitle}</div>}
      {children}
    </div>
  );
}
export { MapPlaceholder };
