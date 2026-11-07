import React from 'react';
import { motion } from 'framer-motion';

export default function Chip({
  label,
  icon: Icon,
  active = false,
  onClick,
  style = {},
  className = '',
}) {
  return (
    <motion.button
      type="button"
      onClick={onClick}
      whileTap={{ scale: 0.95 }}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '6px',
        padding: '8px 16px',
        borderRadius: 'var(--radius-pill)',
        fontSize: '0.88rem',
        fontWeight: 600,
        cursor: 'pointer',
        border: active ? '1.5px solid var(--primary)' : '1px solid var(--border)',
        background: active ? 'var(--primary-light)' : 'var(--surface)',
        color: active ? 'var(--primary)' : 'var(--ink)',
        boxShadow: active ? '0 2px 8px var(--primary-glow)' : 'var(--shadow-sm)',
        transition: 'all 0.15s ease',
        whiteSpace: 'nowrap',
        ...style,
      }}
      className={className}
    >
      {Icon && <Icon size={16} color={active ? 'var(--primary)' : 'currentColor'} />}
      <span>{label}</span>
    </motion.button>
  );
}

