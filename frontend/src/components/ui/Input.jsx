import React from 'react';

export default function Input({
  label,
  error,
  helperText,
  icon: Icon,
  id,
  className = '',
  style = {},
  ...props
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
      <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
        {Icon && (
          <div
            style={{
              position: 'absolute',
              left: '12px',
              color: 'var(--muted)',
              display: 'flex',
              alignItems: 'center',
              pointerEvents: 'none',
            }}
          >
            {React.isValidElement(Icon) ? Icon : <Icon size={18} />}
          </div>
        )}
        <input
          id={id}
          style={{
            paddingLeft: Icon ? '38px' : '14px',
            borderColor: error ? 'var(--danger)' : undefined,
          }}
          {...props}
        />
      </div>
      {error ? (
        <span style={{ display: 'block', color: 'var(--danger)', fontSize: '0.8rem', marginTop: '4px' }}>
          {error}
        </span>
      ) : helperText ? (
        <span style={{ display: 'block', color: 'var(--muted)', fontSize: '0.8rem', marginTop: '4px' }}>
          {helperText}
        </span>
      ) : null}
    </div>
  );
}

