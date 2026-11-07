import React, { useEffect } from 'react';
import { useParams, useNavigate, useLocation, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Check, Clock, MapPin, ArrowRight } from 'lucide-react';
import Button from '../components/ui/Button';
import { triggerConfetti } from '../utils/confetti';

export default function OrderSuccess() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const order = location.state?.order;

  useEffect(() => {
    triggerConfetti();
  }, []);

  return (
    <div
      style={{
        maxWidth: 540,
        margin: '3rem auto',
        textAlign: 'center',
        padding: '2rem 1.5rem',
      }}
    >
      {/* Animated Checkmark Badge */}
      <motion.div
        initial={{ scale: 0, rotate: -45 }}
        animate={{ scale: 1, rotate: 0 }}
        transition={{ type: 'spring', damping: 14, stiffness: 200 }}
        style={{
          width: 90,
          height: 90,
          borderRadius: '50%',
          background: 'var(--success)',
          color: '#FFFFFF',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          margin: '0 auto 1.5rem',
          boxShadow: '0 10px 25px rgba(27, 166, 114, 0.35)',
        }}
      >
        <Check size={48} strokeWidth={3} />
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 15 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
      >
        <span
          style={{
            display: 'inline-block',
            padding: '4px 12px',
            borderRadius: 'var(--radius-pill)',
            background: 'var(--success-bg)',
            color: 'var(--success)',
            fontWeight: 700,
            fontSize: '0.82rem',
            marginBottom: '0.75rem',
          }}
        >
          ORDER CONFIRMED
        </span>
        <h1 style={{ fontSize: '1.85rem', marginBottom: '0.5rem' }}>
          Thank you for your order!
        </h1>
        <p style={{ color: 'var(--muted)', fontSize: '0.95rem', marginBottom: '1.75rem' }}>
          Your delicious meal is now being prepared by the restaurant kitchen.
        </p>

        {/* Order Info Card */}
        <div
          style={{
            background: 'var(--surface)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '1.25rem',
            boxShadow: 'var(--shadow-sm)',
            textAlign: 'left',
            marginBottom: '2rem',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
            <span style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>Order ID</span>
            <strong style={{ color: 'var(--ink)' }}>#{id}</strong>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
            <span style={{ color: 'var(--muted)', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: 4 }}>
              <Clock size={15} color="var(--primary)" /> Estimated Delivery
            </span>
            <strong style={{ color: 'var(--primary)' }}>
              ~{order?.estimated_minutes || 35} minutes
            </strong>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between' }}>
            <span style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>Payment Status</span>
            <span
              style={{
                fontSize: '0.82rem',
                fontWeight: 700,
                color: order?.payment_status === 'PAID' ? 'var(--success)' : 'var(--warning)',
              }}
            >
              {order?.payment_status === 'PAID' ? 'PAID (Online)' : 'PAY ON DELIVERY'}
            </span>
          </div>
        </div>

        {/* Action Buttons */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <Button
            variant="primary"
            size="lg"
            fullWidth
            onClick={() => navigate(`/track/${id}`)}
            style={{ fontWeight: 700 }}
          >
            Track Order Live 🛵
          </Button>

          <Link to="/">
            <Button variant="ghost" size="md" fullWidth>
              Back to Home
            </Button>
          </Link>
        </div>
      </motion.div>
    </div>
  );
}

