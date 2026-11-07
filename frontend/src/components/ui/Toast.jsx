import React from 'react';
import { Toaster } from 'react-hot-toast';

export default function Toast() {
  return (
    <Toaster
      position="top-center"
      toastOptions={{
        duration: 3500,
        style: {
          background: 'var(--surface)',
          color: 'var(--ink)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          boxShadow: 'var(--shadow-md)',
          fontFamily: 'var(--font-body)',
          fontSize: '0.92rem',
          fontWeight: 500,
          padding: '12px 18px',
        },
        success: {
          iconTheme: {
            primary: 'var(--success)',
            secondary: '#FFFFFF',
          },
        },
        error: {
          iconTheme: {
            primary: 'var(--danger)',
            secondary: '#FFFFFF',
          },
        },
      }}
    />
  );
}

