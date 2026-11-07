import React from 'react';
import { motion } from 'framer-motion';

export default function Card({
  children,
  hoverLift = false,
  className = '',
  onClick,
  style = {},
  ...props
}) {
  const CardComponent = hoverLift ? motion.div : 'div';
  const motionProps = hoverLift
    ? {
        whileHover: { y: -4, boxShadow: 'var(--shadow-lift)' },
        transition: { duration: 0.2 },
      }
    : {};

  return (
    <CardComponent
      onClick={onClick}
      style={{
        background: 'var(--surface)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--radius-md)',
        boxShadow: 'var(--shadow-sm)',
        overflow: 'hidden',
        transition: 'background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease',
        cursor: onClick ? 'pointer' : 'default',
        ...style,
      }}
      className={className}
      {...motionProps}
      {...props}
    >
      {children}
    </CardComponent>
  );
}

