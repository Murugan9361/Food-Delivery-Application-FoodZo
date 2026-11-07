import React, { useState, useEffect } from 'react';
import { Tag, Copy, Check, Sparkles } from 'lucide-react';
import api from '../api';
import Skeleton from '../components/ui/Skeleton';
import toast from 'react-hot-toast';

export default function Offers() {
  const [coupons, setCoupons] = useState([]);
  const [loading, setLoading] = useState(true);
  const [copiedCode, setCopiedCode] = useState('');

  useEffect(() => {
    api.get('coupons/')
      .then((res) => setCoupons(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleCopy = (code) => {
    navigator.clipboard.writeText(code);
    setCopiedCode(code);
    toast.success(`Coupon code ${code} copied!`);
    setTimeout(() => setCopiedCode(''), 3000);
  };

  return (
    <div style={{ maxWidth: 840, margin: '0 auto', paddingBottom: '5rem' }}>
      <div style={{ marginBottom: '2rem', textAlign: 'center' }}>
        <h1 style={{ fontSize: '2rem', marginBottom: '0.4rem', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10 }}>
          <Tag size={28} color="var(--primary)" /> Top Deals & Offers
        </h1>
        <p style={{ color: 'var(--muted)', fontSize: '0.95rem' }}>
          Apply these coupon codes during checkout to save big on your FoodZo orders!
        </p>
      </div>

      {loading ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1.5rem' }}>
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} height={160} borderRadius="var(--radius-md)" />
          ))}
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '1.5rem' }}>
          {coupons.map((c) => {
            const isCopied = copiedCode === c.code;
            return (
              <div
                key={c.code}
                style={{
                  background: 'var(--surface)',
                  borderRadius: 'var(--radius-md)',
                  border: '1.5px dashed var(--border)',
                  padding: '1.25rem',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  boxShadow: 'var(--shadow-sm)',
                  position: 'relative',
                }}
              >
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                    <span
                      style={{
                        padding: '4px 12px',
                        borderRadius: 6,
                        background: 'var(--primary-light)',
                        color: 'var(--primary)',
                        fontWeight: 800,
                        fontSize: '0.95rem',
                        letterSpacing: '0.5px',
                      }}
                    >
                      {c.code}
                    </span>
                    {c.first_order_only && (
                      <span
                        style={{
                          fontSize: '0.72rem',
                          fontWeight: 700,
                          color: '#B45309',
                          background: 'var(--warning-bg)',
                          padding: '2px 8px',
                          borderRadius: 999,
                        }}
                      >
                        1ST ORDER ONLY
                      </span>
                    )}
                  </div>

                  <h3 style={{ fontSize: '1rem', color: 'var(--ink)', marginBottom: 6 }}>
                    {c.description}
                  </h3>
                  <p style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                    Minimum order amount: <strong>₹{c.min_order}</strong>
                  </p>
                </div>

                <div style={{ marginTop: '1.25rem', paddingTop: '10px', borderTop: '1px solid var(--border)' }}>
                  <button
                    type="button"
                    onClick={() => handleCopy(c.code)}
                    style={{
                      width: '100%',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 6,
                      padding: '8px 16px',
                      borderRadius: 'var(--radius-pill)',
                      border: '1.5px solid var(--primary)',
                      background: isCopied ? 'var(--success)' : 'transparent',
                      color: isCopied ? '#FFFFFF' : 'var(--primary)',
                      fontWeight: 700,
                      fontSize: '0.85rem',
                      cursor: 'pointer',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    {isCopied ? (
                      <>
                        <Check size={14} /> COPIED!
                      </>
                    ) : (
                      <>
                        <Copy size={14} /> COPY CODE
                      </>
                    )}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

