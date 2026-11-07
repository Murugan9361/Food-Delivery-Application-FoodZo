import React from 'react';

export default function Loader({ text = 'Loading…' }) {
  return (
    <div className="loader-wrap">
      <div style={{ textAlign: 'center' }}>
        <div className="spinner" />
        <p style={{ marginTop: '1rem', color: '#666' }}>{text}</p>
      </div>
    </div>
  );
}

