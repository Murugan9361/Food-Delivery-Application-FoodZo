import React from 'react';
import { motion } from 'framer-motion';

export default function Tabs({
  tabs = [],
  activeTab,
  onChange,
  variant = 'pill', // 'pill' or 'underline'
}) {
  return (
    <div
      style={{
        display: 'flex',
        gap: variant === 'pill' ? '8px' : '24px',
        borderBottom: variant === 'underline' ? '1px solid var(--border)' : 'none',
        overflowX: 'auto',
        paddingBottom: variant === 'underline' ? 0 : '4px',
      }}
    >
      {tabs.map((tab) => {
        const isActive = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onChange(tab.id)}
            style={{
              position: 'relative',
              padding: variant === 'pill' ? '8px 18px' : '10px 4px',
              fontSize: '0.92rem',
              fontWeight: 600,
              color: isActive ? 'var(--primary)' : 'var(--muted)',
              borderRadius: variant === 'pill' ? 'var(--radius-pill)' : 0,
              background: variant === 'pill' && isActive ? 'var(--primary-light)' : 'transparent',
              border: variant === 'pill' ? '1px solid ' + (isActive ? 'var(--primary)' : 'var(--border)') : 'none',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
              transition: 'color 0.15s ease',
            }}
          >
            {tab.label}
            {tab.count !== undefined && (
              <span
                style={{
                  marginLeft: 6,
                  fontSize: '0.75rem',
                  padding: '1px 6px',
                  borderRadius: 999,
                  background: isActive ? 'var(--primary)' : 'var(--border)',
                  color: isActive ? '#FFFFFF' : 'var(--muted)',
                }}
              >
                {tab.count}
              </span>
            )}
            {variant === 'underline' && isActive && (
              <motion.div
                layoutId="activeUnderline"
                style={{
                  position: 'absolute',
                  bottom: -1,
                  left: 0,
                  right: 0,
                  height: 3,
                  background: 'var(--primary)',
                  borderRadius: '3px 3px 0 0',
                }}
              />
            )}
          </button>
        );
      })}
    </div>
  );
}

