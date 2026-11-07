import React from 'react';
import { motion } from 'framer-motion';

export default function Toggle({
  checked = false,
  onChange,
  label,
  id,
}) {
  return (
    <label
      htmlFor={id}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '10px',
        cursor: 'pointer',
        userSelect: 'none',
      }}
    >
      <input
        type="checkbox"
        id={id}
        checked={checked}
        onChange={(e) => onChange && onChange(e.target.checked)}
        style={{ display: 'none' }}
      />
      <div
        style={{
          width: 44,
          height: 24,
          borderRadius: 999,
          background: checked ? 'var(--primary)' : 'var(--border)',
          padding: 2,
          display: 'flex',
          alignItems: 'center',
          transition: 'background-color 0.2s ease',
        }}
      >
        <motion.div
          animate={{ x: checked ? 20 : 0 }}
          transition={{ type: 'spring', stiffness: 500, damping: 30 }}
          style={{
            width: 20,
            height: 20,
            borderRadius: '50%',
            background: '#FFFFFF',
            boxShadow: '0 1px 3px rgba(0,0,0,0.2)',
          }}
        />
      </div>
      {label && (
        <span style={{ fontSize: '0.92rem', fontWeight: 600, color: 'var(--ink)' }}>
          {label}
        </span>
      )}
    </label>
  );
}

