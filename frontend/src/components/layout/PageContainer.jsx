import React from 'react';
import { motion } from 'framer-motion';

export default function PageContainer({
  children,
  maxWidth = 'var(--max-content-width)',
  className = '',
  style = {},
}) {
  return (
    <motion.main
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.2 }}
      style={{
        maxWidth,
        margin: '0 auto',
        padding: 'var(--space-4)',
        minHeight: 'calc(100vh - var(--header-height) - var(--bottom-nav-height))',
        ...style,
      }}
      className={`page-container ${className}`}
    >
      {children}
    </motion.main>
  );
}

