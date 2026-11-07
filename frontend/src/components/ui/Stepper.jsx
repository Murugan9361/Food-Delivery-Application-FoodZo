import React from 'react';
import { Check } from 'lucide-react';

const DEFAULT_STEPS = [
  { key: 'PLACED', label: 'Order Placed' },
  { key: 'PREPARING', label: 'Kitchen Preparing' },
  { key: 'READY', label: 'Food Ready' },
  { key: 'OUT_FOR_DELIVERY', label: 'Out for Delivery' },
  { key: 'DELIVERED', label: 'Delivered' },
];

export default function Stepper({ status, orientation = 'horizontal' }) {
  if (status === 'CANCELLED') {
    return (
      <div
        style={{
          padding: '10px 16px',
          borderRadius: 'var(--radius-sm)',
          background: 'var(--danger-bg)',
          color: 'var(--danger)',
          fontWeight: 600,
          fontSize: '0.9rem',
          textAlign: 'center',
        }}
      >
        ❌ This order has been cancelled.
      </div>
    );
  }

  const currentIdx = DEFAULT_STEPS.findIndex((s) => s.key === status);

  if (orientation === 'vertical') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
        {DEFAULT_STEPS.map((step, idx) => {
          const isDone = idx < currentIdx;
          const isActive = idx === currentIdx;
          return (
            <div key={step.key} style={{ display: 'flex', gap: '14px', position: 'relative' }}>
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                <div
                  style={{
                    width: 28,
                    height: 28,
                    borderRadius: '50%',
                    background: isDone
                      ? 'var(--success)'
                      : isActive
                      ? 'var(--primary)'
                      : 'var(--border)',
                    color: '#FFFFFF',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '0.8rem',
                    fontWeight: 700,
                    zIndex: 2,
                    boxShadow: isActive ? '0 0 0 4px var(--primary-glow)' : 'none',
                  }}
                >
                  {isDone ? <Check size={14} strokeWidth={3} /> : idx + 1}
                </div>
                {idx < DEFAULT_STEPS.length - 1 && (
                  <div
                    style={{
                      width: 2,
                      flex: 1,
                      minHeight: 28,
                      background: isDone ? 'var(--success)' : 'var(--border)',
                      margin: '2px 0',
                    }}
                  />
                )}
              </div>
              <div style={{ paddingBottom: '16px', paddingTop: '3px' }}>
                <div
                  style={{
                    fontWeight: isActive || isDone ? 700 : 500,
                    color: isActive ? 'var(--primary)' : isDone ? 'var(--ink)' : 'var(--muted)',
                    fontSize: '0.92rem',
                  }}
                >
                  {step.label}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        margin: '1.25rem 0',
        overflowX: 'auto',
        paddingBottom: '4px',
      }}
    >
      {DEFAULT_STEPS.map((step, idx) => {
        const isDone = idx < currentIdx;
        const isActive = idx === currentIdx;
        return (
          <React.Fragment key={step.key}>
            {idx > 0 && (
              <div
                style={{
                  flex: 1,
                  height: 3,
                  minWidth: 16,
                  background: isDone ? 'var(--success)' : 'var(--border)',
                  transition: 'background-color 0.3s ease',
                }}
              />
            )}
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', flexShrink: 0 }}>
              <div
                style={{
                  width: 26,
                  height: 26,
                  borderRadius: '50%',
                  background: isDone
                    ? 'var(--success)'
                    : isActive
                    ? 'var(--primary)'
                    : 'var(--border)',
                  color: '#FFFFFF',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  boxShadow: isActive ? '0 0 0 3px var(--primary-glow)' : 'none',
                }}
              >
                {isDone ? <Check size={13} strokeWidth={3} /> : idx + 1}
              </div>
              <span
                style={{
                  fontSize: '0.68rem',
                  color: isActive ? 'var(--primary)' : isDone ? 'var(--ink)' : 'var(--muted)',
                  fontWeight: isActive ? 700 : 500,
                  marginTop: 4,
                  textAlign: 'center',
                  maxWidth: 64,
                }}
              >
                {step.label}
              </span>
            </div>
          </React.Fragment>
        );
      })}
    </div>
  );
}

