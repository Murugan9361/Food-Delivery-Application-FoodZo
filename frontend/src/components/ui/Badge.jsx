import React from 'react';

export default function Badge({
  children,
  variant = 'neutral',
  size = 'md',
  icon: Icon,
  style = {},
  className = '',
}) {
  const variants = {
    neutral: { background: 'var(--border)', color: 'var(--ink)' },
    primary: { background: 'var(--primary-light)', color: 'var(--primary)' },
    success: { background: 'var(--success-bg)', color: 'var(--success)' },
    warning: { background: 'var(--warning-bg)', color: 'var(--warning)' },
    danger: { background: 'var(--danger-bg)', color: 'var(--danger)' },
    star: { background: 'var(--warning-bg)', color: '#B45309' },
  };

  const sizes = {
    sm: { padding: '2px 8px', fontSize: '0.72rem' },
    md: { padding: '4px 10px', fontSize: '0.8rem' },
  };

  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '4px',
        borderRadius: 'var(--radius-pill)',
        fontWeight: 600,
        ...sizes[size],
        ...variants[variant],
        ...style,
      }}
      className={className}
    >
      {Icon && <Icon size={size === 'sm' ? 11 : 13} />}
      {children}
    </span>
  );
}

