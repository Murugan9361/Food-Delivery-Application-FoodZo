import React from 'react';
import { MapPin, Navigation, AlertCircle, X } from 'lucide-react';
import Button from './ui/Button';

export default function LocationGate({
  isOpen,
  onClose,
  onAllowLocation,
  onSelectManual,
  permissionState,
  loading,
  error,
}) {
  if (!isOpen) return null;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.55)',
        backdropFilter: 'blur(4px)',
        zIndex: 9999,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1rem',
      }}
    >
      <div
        style={{
          backgroundColor: 'var(--surface)',
          borderRadius: 'var(--radius-lg)',
          boxShadow: 'var(--shadow-xl)',
          maxWidth: 420,
          width: '100%',
          padding: '1.75rem',
          position: 'relative',
          border: '1px solid var(--border)',
          textAlign: 'center',
        }}
      >
        <button
          onClick={onClose}
          style={{
            position: 'absolute',
            top: '1rem',
            right: '1rem',
            background: 'none',
            border: 'none',
            cursor: 'pointer',
            color: 'var(--muted)',
          }}
          aria-label="Close"
        >
          <X size={20} />
        </button>

        <div
          style={{
            width: 64,
            height: 64,
            borderRadius: '50%',
            backgroundColor: 'rgba(255, 107, 53, 0.12)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 1.25rem',
            color: 'var(--primary)',
          }}
        >
          <Navigation size={32} />
        </div>

        <h3 style={{ fontSize: '1.25rem', fontWeight: 700, marginBottom: '0.5rem' }}>
          Enable Device Location
        </h3>
        <p style={{ color: 'var(--muted)', fontSize: '0.9rem', lineHeight: 1.5, marginBottom: '1.5rem' }}>
          FoodZo uses your GPS location to calculate exact delivery times, show live restaurant distances, and dispatch nearby delivery partners.
        </p>

        {error && (
          <div
            style={{
              padding: '0.75rem',
              backgroundColor: 'rgba(229, 72, 77, 0.1)',
              borderRadius: 'var(--radius-sm)',
              color: 'var(--danger)',
              fontSize: '0.85rem',
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.5rem',
              textAlign: 'left',
              marginBottom: '1.25rem',
            }}
          >
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>{error}</span>
          </div>
        )}

        {permissionState === 'denied' ? (
          <div style={{ textAlign: 'left', fontSize: '0.85rem', color: 'var(--muted)', marginBottom: '1.25rem' }}>
            <p style={{ fontWeight: 600, color: 'var(--ink)' }}>How to unblock location:</p>
            <ol style={{ paddingLeft: '1.2rem', marginTop: '0.25rem', lineHeight: 1.4 }}>
              <li>Click the lock/settings icon in your browser URL bar</li>
              <li>Toggle <strong>Location</strong> permissions to <strong>Allow</strong></li>
              <li>Reload the page to detect your location</li>
            </ol>
          </div>
        ) : null}

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <Button
            variant="primary"
            onClick={onAllowLocation}
            loading={loading}
            icon={<Navigation size={18} />}
            style={{ width: '100%', justifyContent: 'center' }}
          >
            Use My Current Location
          </Button>

          <Button
            variant="outline"
            onClick={onSelectManual}
            icon={<MapPin size={18} />}
            style={{ width: '100%', justifyContent: 'center' }}
          >
            Select Location Manually
          </Button>
        </div>
      </div>
    </div>
  );
}
