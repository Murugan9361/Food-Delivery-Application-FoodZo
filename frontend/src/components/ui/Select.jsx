import React from 'react';

export default function Select({
  label,
  options = [],
  value,
  onChange,
  id,
  className = '',
  style = {},
}) {
  return (
    <div style={{ marginBottom: '1rem', width: '100%', ...style }} className={className}>
      {label && (
        <label
          htmlFor={id}
          style={{
            display: 'block',
            fontSize: '0.88rem',
            fontWeight: 600,
            color: 'var(--ink)',
            marginBottom: '0.4rem',
          }}
        >
          {label}
        </label>
      )}
      <select
        id={id}
        value={value}
        onChange={onChange}
        style={{
          cursor: 'pointer',
        }}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}

