import React from 'react';
import { motion } from 'framer-motion';
import { Plus, Minus } from 'lucide-react';

export default function QtyStepper({
  quantity,
  onIncrement,
  onDecrement,
  size = 'md',
}) {
  const isSm = size === 'sm';

  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        background: 'var(--surface)',
        border: '1.5px solid var(--primary)',
        borderRadius: 'var(--radius-pill)',
        boxShadow: 'var(--shadow-sm)',
        overflow: 'hidden',
        height: isSm ? 28 : 34,
      }}
    >
      <motion.button
        type="button"
        whileTap={{ scale: 0.85 }}
        onClick={onDecrement}
        aria-label="Decrease quantity"
        style={{
          width: isSm ? 28 : 34,
          height: '100%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--primary)',
          cursor: 'pointer',
        }}
      >
        <Minus size={isSm ? 12 : 15} strokeWidth={2.5} />
      </motion.button>
      <span
        style={{
          minWidth: isSm ? 22 : 28,
          textAlign: 'center',
          fontWeight: 700,
          fontSize: isSm ? '0.82rem' : '0.92rem',
          color: 'var(--primary)',
          userSelect: 'none',
        }}
      >
        {quantity}
      </span>
      <motion.button
        type="button"
        whileTap={{ scale: 0.85 }}
        onClick={onIncrement}
        aria-label="Increase quantity"
        style={{
          width: isSm ? 28 : 34,
          height: '100%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--primary)',
          cursor: 'pointer',
        }}
      >
        <Plus size={isSm ? 12 : 15} strokeWidth={2.5} />
      </motion.button>
    </div>
  );
}

