import React from 'react';

export default function Skeleton({
  variant = 'rect',
  width,
  height,
  borderRadius,
  style = {},
  className = '',
}) {
  const getRadius = () => {
    if (borderRadius) return borderRadius;
    if (variant === 'circle') return '50%';
    if (variant === 'pill') return 'var(--radius-pill)';
    return 'var(--radius-sm)';
  };

  return (
    <div
      style={{
        width: width || '100%',
        height: height || (variant === 'text' ? '1rem' : '100%'),
        borderRadius: getRadius(),
        background: 'linear-gradient(90deg, var(--border) 0%, var(--surface) 50%, var(--border) 100%)',
        backgroundSize: '200% 100%',
        animation: 'skeleton-pulse 1.4s ease-in-out infinite',
        display: 'inline-block',
        ...style,
      }}
      className={className}
    />
  );
}

