import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { QrCode, ExternalLink, Copy, Check, ShieldCheck, X, Smartphone, ArrowRight } from 'lucide-react';
import Button from './ui/Button';
import toast from 'react-hot-toast';
import api from '../api';

export default function RazorpayQrModal({
  isOpen,
  onClose,
  amount = 0,
  orderId = null,
  onPaymentSuccess,
  isSubmitting = false,
}) {
  const [copied, setCopied] = useState(false);
  const [config, setConfig] = useState({
    razorpay_handle: 'razorpay.me/@murugan9348',
    razorpay_url: 'https://razorpay.me/@murugan9348',
    razorpay_merchant_name: 'Murugan',
    upi_id: 'murugan9348@razorpay',
  });

  useEffect(() => {
    if (!isOpen) return;
    api.get('payment-config/')
      .then((res) => {
        if (res.data) setConfig((prev) => ({ ...prev, ...res.data }));
      })
      .catch(() => {
        // Fallback to defaults
      });
  }, [isOpen]);

  if (!isOpen) return null;

  const paymentUrl = config.razorpay_url || `https://${config.razorpay_handle}`;
  // Generate QR pointing to Razorpay handle link
  const qrImageSrc = `https://api.qrserver.com/v1/create-qr-code/?size=250x250&margin=10&data=${encodeURIComponent(paymentUrl)}`;

  const handleCopyLink = () => {
    navigator.clipboard.writeText(paymentUrl);
    setCopied(true);
    toast.success('Razorpay payment link copied!');
    setTimeout(() => setCopied(false), 2500);
  };

  const formattedAmount = Number(amount || 0).toFixed(2);

  return (
    <AnimatePresence>
      <div
        style={{
          position: 'fixed',
          inset: 0,
          zIndex: 9999,
          background: 'rgba(15, 23, 42, 0.75)',
          backdropFilter: 'blur(5px)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '1rem',
        }}
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, scale: 0.92, y: 15 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.92, y: 15 }}
          transition={{ duration: 0.2 }}
          onClick={(e) => e.stopPropagation()}
          style={{
            background: 'var(--surface)',
            color: 'var(--ink)',
            borderRadius: 'var(--radius-lg, 16px)',
            maxWidth: 440,
            width: '100%',
            boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
            border: '1px solid var(--border)',
            overflow: 'hidden',
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          {/* Header Banner */}
          <div
            style={{
              background: 'linear-gradient(135deg, #02042B 0%, #0C2340 50%, #0C366B 100%)',
              color: '#FFFFFF',
              padding: '1.25rem 1.5rem',
              position: 'relative',
            }}
          >
            <button
              type="button"
              onClick={onClose}
              style={{
                position: 'absolute',
                top: 14,
                right: 14,
                background: 'rgba(255, 255, 255, 0.15)',
                border: 'none',
                borderRadius: '50%',
                width: 30,
                height: 30,
                color: '#FFFFFF',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <X size={18} />
            </button>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
              <div
                style={{
                  background: '#3395FF',
                  borderRadius: 6,
                  padding: '3px 8px',
                  fontSize: '0.75rem',
                  fontWeight: 800,
                  letterSpacing: '0.5px',
                }}
              >
                Razorpay
              </div>
              <span style={{ fontSize: '0.78rem', color: '#93C5FD', display: 'flex', alignItems: 'center', gap: 4 }}>
                <ShieldCheck size={14} /> Instant UPI & Card Gateway
              </span>
            </div>

            <h3 style={{ margin: 0, fontSize: '1.25rem', fontWeight: 800, color: '#FFFFFF' }}>
              Scan QR to Pay
            </h3>
            <p style={{ margin: '4px 0 0', fontSize: '0.82rem', color: '#CBD5E1' }}>
              Merchant: <strong>{config.razorpay_merchant_name}</strong> (@{config.razorpay_handle.replace('razorpay.me/@', '')})
            </p>
          </div>

          {/* Modal Body */}
          <div style={{ padding: '1.5rem', textAlign: 'center' }}>
            {/* Amount Callout */}
            <div
              style={{
                background: 'var(--primary-light, #EFF6FF)',
                border: '1px solid #BFDBFE',
                borderRadius: 12,
                padding: '10px 14px',
                marginBottom: '1.25rem',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
              }}
            >
              <span style={{ fontSize: '0.88rem', color: 'var(--muted)', fontWeight: 600 }}>
                {orderId ? `Order #${orderId} Total:` : 'Total Amount Payable:'}
              </span>
              <span style={{ fontSize: '1.35rem', fontWeight: 800, color: 'var(--primary, #0284C7)' }}>
                ₹{formattedAmount}
              </span>
            </div>

            {/* Authentic Standee QR Container */}
            <div
              style={{
                background: '#FFFFFF',
                padding: '10px',
                borderRadius: 14,
                border: '2px solid #93C5FD',
                display: 'inline-block',
                boxShadow: '0 10px 25px rgba(2, 132, 199, 0.15)',
                marginBottom: '1rem',
                maxWidth: 280,
              }}
            >
              <img
                src="/razorpay-qr.jpg"
                alt="Murugan Razorpay QR Standee"
                style={{
                  maxHeight: 330,
                  width: '100%',
                  display: 'block',
                  borderRadius: 10,
                  objectFit: 'contain',
                }}
                onError={(e) => {
                  e.target.src = qrImageSrc;
                }}
              />
              <div
                style={{
                  marginTop: 8,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 6,
                  fontSize: '0.74rem',
                  color: '#1E293B',
                  fontWeight: 700,
                }}
              >
                <Smartphone size={14} color="#0284C7" /> Scan & Pay with Any UPI App
              </div>
            </div>

            {/* Razorpay Handle Link Actions */}
            <div
              style={{
                background: 'var(--border, #F1F5F9)',
                borderRadius: 8,
                padding: '8px 12px',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: 8,
                fontSize: '0.82rem',
                marginBottom: '1.25rem',
              }}
            >
              <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontWeight: 600, color: '#0369A1' }}>
                {config.razorpay_handle}
              </span>
              <div style={{ display: 'flex', gap: 6, flexShrink: 0 }}>
                <button
                  type="button"
                  onClick={handleCopyLink}
                  style={{
                    background: 'var(--surface, #FFFFFF)',
                    border: '1px solid var(--border)',
                    borderRadius: 6,
                    padding: '4px 8px',
                    fontSize: '0.75rem',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                    color: 'var(--ink)',
                  }}
                  title="Copy payment link"
                >
                  {copied ? <Check size={12} color="var(--success, #16A34A)" /> : <Copy size={12} />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
                <a
                  href={paymentUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{
                    background: '#0284C7',
                    color: '#FFFFFF',
                    border: 'none',
                    borderRadius: 6,
                    padding: '4px 8px',
                    fontSize: '0.75rem',
                    textDecoration: 'none',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                    fontWeight: 600,
                  }}
                >
                  Pay ↗
                </a>
              </div>
            </div>

            {/* Confirmation Action Button */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <Button
                variant="primary"
                size="lg"
                fullWidth
                loading={isSubmitting}
                onClick={onPaymentSuccess}
                style={{
                  fontWeight: 700,
                  fontSize: '0.98rem',
                  background: 'linear-gradient(135deg, #10B981 0%, #059669 100%)',
                  border: 'none',
                }}
              >
                <Check size={18} style={{ marginRight: 6 }} /> I Have Completed Payment (₹{formattedAmount})
              </Button>

              <button
                type="button"
                onClick={onClose}
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: 'var(--muted)',
                  fontSize: '0.8rem',
                  cursor: 'pointer',
                  padding: '6px',
                }}
              >
                Cancel / Choose Another Payment Method
              </button>
            </div>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
