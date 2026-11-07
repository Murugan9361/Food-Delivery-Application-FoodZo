import React from 'react';
import { motion } from 'framer-motion';

export default function IconButton({
  icon: Icon,
  size = 'md',
  variant = 'surface',
  onClick,
  ariaLabel,
  disabled = false,
  className = '',
  ...props
}) {
  const sizes = {
    sm: { width: 32, height: 32, iconSize: 16 },
    md: { width: 40, height: 40, iconSize: 20 },
    lg: { width: 48, height: 48, iconSize: 24 },
  };

  const variants = {
    surface: {
      background: 'var(--surface)',
      border: '1px solid var(--border)',
      color: 'var(--ink)',
      boxShadow: 'var(--shadow-sm)',
    },
    primary: {
      background: 'var(--primary)',
      color: '#FFFFFF',
    },
    ghost: {
      background: 'transparent',
      color: 'var(--muted)',
    },
  };

  return (
    <motion.button
      type="button"
      onClick={disabled ? undefined : onClick}
      whileTap={disabled ? {} : { scale: 0.92 }}
      whileHover={disabled ? {} : { scale: 1.05 }}
      aria-label={ariaLabel}
      disabled={disabled}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        borderRadius: '50%',
        cursor: disabled ? 'not-allowed' : 'pointer',
        opacity: disabled ? 0.5 : 1,
        transition: 'all 0.15s ease',
        ...sizes[size],
        ...variants[variant],
      }}
      className={className}
      {...props}
    >
      {Icon && <Icon size={sizes[size].iconSize} />}
    </motion.button>
  );
}

