import React from 'react';
import { Clock, ShieldCheck, Mail, LogOut } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import Button from '../../components/ui/Button';
import Card from '../../components/ui/Card';

export default function OwnerPending() {
  const { logout } = useAuth();

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'var(--bg)',
        padding: '1.5rem',
      }}
    >
      <Card
        style={{
          maxWidth: 480,
          width: '100%',
          padding: '2.5rem 2rem',
          textAlign: 'center',
          boxShadow: 'var(--shadow-xl)',
        }}
      >
        <div
          style={{
            width: 72,
            height: 72,
            borderRadius: '50%',
            backgroundColor: 'rgba(245, 166, 35, 0.12)',
            color: 'var(--warning)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            margin: '0 auto 1.5rem',
          }}
        >
          <Clock size={36} />
        </div>

        <h2 style={{ fontSize: '1.5rem', fontWeight: 800, marginBottom: '0.75rem', color: 'var(--ink)' }}>
          Application Under Review
        </h2>

        <p style={{ color: 'var(--muted)', fontSize: '0.95rem', lineHeight: 1.6, marginBottom: '1.5rem' }}>
          Thank you for partnering with <strong>FoodZo</strong>! Our compliance and onboarding team is reviewing your restaurant details and safety credentials.
        </p>

        <div
          style={{
            backgroundColor: 'var(--bg)',
            border: '1px solid var(--border)',
            borderRadius: 'var(--radius-md)',
            padding: '1rem',
            textAlign: 'left',
            marginBottom: '1.5rem',
            fontSize: '0.85rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem', fontWeight: 600, color: 'var(--ink)' }}>
            <ShieldCheck size={16} color="var(--primary)" />
            <span>Verification Checklist</span>
          </div>
          <ul style={{ margin: 0, paddingLeft: '1.25rem', color: 'var(--muted)', lineHeight: 1.6 }}>
            <li>Food Safety & Hygiene compliance</li>
            <li>Store location & delivery radius mapping</li>
            <li>Partner payout and banking verification</li>
          </ul>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <Button
            variant="outline"
            onClick={() => window.location.reload()}
            style={{ width: '100%', justifyContent: 'center' }}
          >
            Check Status Again
          </Button>

          <Button
            variant="ghost"
            onClick={logout}
            icon={<LogOut size={16} />}
            style={{ width: '100%', justifyContent: 'center', color: 'var(--muted)' }}
          >
            Sign Out
          </Button>
        </div>
      </Card>
    </div>
  );
}
