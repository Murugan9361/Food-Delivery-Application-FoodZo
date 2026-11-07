import React from 'react';
import { motion } from 'framer-motion';

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  loading = false,
  disabled = false,
  icon: Icon,
  className = '',
  onClick,
  type = 'button',
  ...props
}) {
  const baseStyle = {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '8px',
    borderRadius: 'var(--radius-pill)',
    fontWeight: 600,
    cursor: disabled || loading ? 'not-allowed' : 'pointer',
    opacity: disabled || loading ? 0.6 : 1,
    width: fullWidth ? '100%' : 'auto',
    transition: 'all 0.18s ease',
  };

  const sizeStyles = {
    sm: { padding: '6px 14px', fontSize: '0.85rem' },
    md: { padding: '10px 20px', fontSize: '0.95rem' },
    lg: { padding: '14px 28px', fontSize: '1.05rem' },
  };

  const variantStyles = {
    primary: {
      background: 'var(--primary)',
      color: '#FFFFFF',
      boxShadow: 'var(--shadow-sm)',
    },
    secondary: {
      background: 'var(--primary-light)',
      color: 'var(--primary)',
    },
    outline: {
      background: 'transparent',
      border: '1.5px solid var(--border)',
      color: 'var(--ink)',
    },
    ghost: {
      background: 'transparent',
      color: 'var(--ink)',
    },
    danger: {
      background: 'var(--danger)',
      color: '#FFFFFF',
    },
    gold: {
      background: 'var(--star)',
      color: '#1C1C28',
    },
  };

  return (
    <motion.button
      type={type}
      onClick={disabled || loading ? undefined : onClick}
      whileTap={disabled || loading ? {} : { scale: 0.97 }}
      style={{
        ...baseStyle,
        ...sizeStyles[size],
        ...variantStyles[variant],
      }}
      className={className}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? (
        <span
          style={{
            width: 16,
            height: 16,
            border: '2px solid rgba(255,255,255,0.4)',
            borderTopColor: '#FFFFFF',
            borderRadius: '50%',
            animation: 'spin 0.6s linear infinite',
            display: 'inline-block',
          }}
        />
      ) : (
        <>
          {Icon && (React.isValidElement(Icon) ? Icon : <Icon size={size === 'sm' ? 14 : 18} />)}
          {children}
        </>
      )}
    </motion.button>
  );
}

