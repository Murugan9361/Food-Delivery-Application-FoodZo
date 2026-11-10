import React, { useState, useRef, useEffect } from 'react';

export default function OtpInput({
  length = 6,
  value = '',
  onChange,
  onComplete,
  disabled = false,
  error = false,
}) {
  const [digits, setDigits] = useState(() => {
    const arr = Array(length).fill('');
    const strVal = String(value || '');
    for (let i = 0; i < length && i < strVal.length; i++) {
      arr[i] = strVal[i];
    }
    return arr;
  });

  const inputsRef = useRef([]);

  useEffect(() => {
    if (value !== undefined) {
      const arr = Array(length).fill('');
      const strVal = String(value || '');
      for (let i = 0; i < length && i < strVal.length; i++) {
        arr[i] = strVal[i];
      }
      setDigits(arr);
    }
  }, [value, length]);

  const focusInput = (index) => {
    if (inputsRef.current[index]) {
      inputsRef.current[index].focus();
      inputsRef.current[index].select();
    }
  };

  const handleChange = (e, index) => {
    const val = e.target.value;
    const char = val.slice(-1);

    if (char && !/^\d$/.test(char)) return;

    const newDigits = [...digits];
    newDigits[index] = char;
    setDigits(newDigits);

    const fullCode = newDigits.join('');
    if (onChange) onChange(fullCode);

    if (char && index < length - 1) {
      focusInput(index + 1);
    }

    if (fullCode.length === length && !newDigits.includes('') && onComplete) {
      onComplete(fullCode);
    }
  };

  const handleKeyDown = (e, index) => {
    if (e.key === 'Backspace') {
      if (!digits[index] && index > 0) {
        focusInput(index - 1);
      } else {
        const newDigits = [...digits];
        newDigits[index] = '';
        setDigits(newDigits);
        if (onChange) onChange(newDigits.join(''));
      }
    } else if (e.key === 'ArrowLeft' && index > 0) {
      e.preventDefault();
      focusInput(index - 1);
    } else if (e.key === 'ArrowRight' && index < length - 1) {
      e.preventDefault();
      focusInput(index + 1);
    }
  };

  const handlePaste = (e) => {
    e.preventDefault();
    const pasteData = e.clipboardData.getData('text').trim();
    const cleanNumbers = pasteData.replace(/\D/g, '').slice(0, length);
    if (!cleanNumbers) return;

    const newDigits = Array(length).fill('');
    for (let i = 0; i < cleanNumbers.length; i++) {
      newDigits[i] = cleanNumbers[i];
    }
    setDigits(newDigits);

    const fullCode = newDigits.join('');
    if (onChange) onChange(fullCode);

    const nextIndex = Math.min(cleanNumbers.length, length - 1);
    focusInput(nextIndex);

    if (cleanNumbers.length === length && onComplete) {
      onComplete(cleanNumbers);
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        gap: '8px',
        justifyContent: 'center',
        margin: '1rem 0',
      }}
      role="group"
      aria-label="One-time password input"
    >
      {digits.map((digit, idx) => (
        <input
          key={idx}
          ref={(el) => (inputsRef.current[idx] = el)}
          type="text"
          inputMode="numeric"
          pattern="[0-9]*"
          maxLength={1}
          value={digit}
          disabled={disabled}
          onChange={(e) => handleChange(e, idx)}
          onKeyDown={(e) => handleKeyDown(e, idx)}
          onPaste={handlePaste}
          aria-label={`Digit ${idx + 1}`}
          aria-invalid={error ? 'true' : 'false'}
          style={{
            width: '44px',
            height: '52px',
            textAlign: 'center',
            fontSize: '1.4rem',
            fontWeight: 800,
            borderRadius: '8px',
            border: error
              ? '2px solid var(--danger, #ef4444)'
              : digit
              ? '2px solid var(--primary, #ff6b35)'
              : '1.5px solid var(--border, #cbd5e1)',
            backgroundColor: 'var(--surface, #ffffff)',
            color: 'var(--ink, #0f172a)',
            outline: 'none',
            transition: 'all 0.15s ease',
            boxShadow: '0 1px 2px rgba(0,0,0,0.05)',
          }}
          onFocus={(e) => {
            e.target.style.borderColor = 'var(--primary, #ff6b35)';
            e.target.style.boxShadow = '0 0 0 3px rgba(255,107,53,0.15)';
          }}
          onBlur={(e) => {
            e.target.style.borderColor = error
              ? 'var(--danger, #ef4444)'
              : digit
              ? 'var(--primary, #ff6b35)'
              : 'var(--border, #cbd5e1)';
            e.target.style.boxShadow = '0 1px 2px rgba(0,0,0,0.05)';
          }}
        />
      ))}
    </div>
  );
}
