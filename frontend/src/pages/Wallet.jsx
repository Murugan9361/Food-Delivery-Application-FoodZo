import React, { useState, useEffect } from 'react';
import { Wallet as WalletIcon, Plus, ArrowUpRight, ArrowDownLeft, Share2, Copy, Check } from 'lucide-react';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Input from '../components/ui/Input';
import RazorpayQrModal from '../components/RazorpayQrModal';
import api from '../api';
import toast from 'react-hot-toast';

export default function Wallet() {
  const [wallet, setWallet] = useState(null);
  const [profile, setProfile] = useState(null);
  const [topUpAmount, setTopUpAmount] = useState(250);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [copied, setCopied] = useState(false);
  const [razorpayModalOpen, setRazorpayModalOpen] = useState(false);

  const fetchWallet = async () => {
    try {
      const [wRes, pRes] = await Promise.all([
        api.get('wallet/'),
        api.get('profile/'),
      ]);
      setWallet(wRes.data);
      setProfile(pRes.data);
    } catch {
      toast.error('Failed to load wallet data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWallet();
  }, []);

  const handleTopUp = async () => {
    if (topUpAmount <= 0) return;
    setSubmitting(true);
    try {
      const res = await api.post('wallet/', { amount: Number(topUpAmount) });
      setWallet(res.data);
      toast.success(`₹${topUpAmount} added to FoodZo Cash!`);
    } catch {
      toast.error('Failed to add money');
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopyReferral = () => {
    if (!profile?.referral_code) return;
    navigator.clipboard.writeText(profile.referral_code);
    setCopied(true);
    toast.success('Referral code copied!');
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading) {
    return <div style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>Loading FoodZo Wallet...</div>;
  }

  return (
    <div style={{ maxWidth: 840, margin: '1rem auto', display: 'flex', flexDirection: 'column', gap: '1.5rem', padding: '0 1rem' }}>
      <div>
        <h1 style={{ fontSize: '1.6rem', fontWeight: 800, margin: 0 }}>FoodZo Cash Wallet</h1>
        <p style={{ color: 'var(--muted)', fontSize: '0.88rem', margin: '0.25rem 0 0' }}>
          Instant 1-click checkout, instant refund guarantees, and cash bonuses.
        </p>
      </div>

      {/* Balance Card */}
      <Card
        style={{
          background: 'linear-gradient(135deg, #FF6B35 0%, #FFA07A 100%)',
          color: '#fff',
          padding: '2rem',
          borderRadius: 'var(--radius-lg)',
          boxShadow: 'var(--shadow-xl)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ fontSize: '0.85rem', textTransform: 'uppercase', letterSpacing: '1px', opacity: 0.9 }}>
              Available Balance
            </div>
            <div style={{ fontSize: '2.5rem', fontWeight: 900, marginTop: '0.25rem' }}>
              ₹{Number(wallet?.balance || 0).toFixed(2)}
            </div>
          </div>
          <div style={{ width: 56, height: 56, borderRadius: '50%', backgroundColor: 'rgba(255,255,255,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <WalletIcon size={30} />
          </div>
        </div>

        <div style={{ marginTop: '1.5rem', paddingTop: '1.25rem', borderTop: '1px solid rgba(255,255,255,0.25)', display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
          <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>Quick Recharge:</span>
          {[100, 250, 500, 1000].map((amt) => (
            <button
              key={amt}
              type="button"
              onClick={() => setTopUpAmount(amt)}
              style={{
                backgroundColor: topUpAmount === amt ? '#fff' : 'rgba(255,255,255,0.2)',
                color: topUpAmount === amt ? 'var(--primary)' : '#fff',
                border: 'none',
                padding: '0.35rem 0.85rem',
                borderRadius: 999,
                fontWeight: 700,
                fontSize: '0.82rem',
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              + ₹{amt}
            </button>
          ))}
          <div style={{ marginLeft: 'auto', display: 'flex', gap: 8 }}>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setRazorpayModalOpen(true)}
              style={{ fontWeight: 700, backgroundColor: 'rgba(255,255,255,0.15)', color: '#FFFFFF', borderColor: 'rgba(255,255,255,0.4)' }}
            >
              Pay via Razorpay QR ↗
            </Button>
            <Button
              variant="surface"
              size="sm"
              onClick={handleTopUp}
              loading={submitting}
              style={{ fontWeight: 700 }}
            >
              Add ₹{topUpAmount}
            </Button>
          </div>
        </div>
      </Card>

      {/* Referral Bonus Card */}
      <Card style={{ padding: '1.5rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', border: '1px solid var(--border)' }}>
        <div style={{ maxWidth: 440 }}>
          <div style={{ fontWeight: 800, fontSize: '1.05rem', color: 'var(--ink)' }}>
            Refer Friends & Earn ₹100 FoodZo Cash! 🎁
          </div>
          <div style={{ fontSize: '0.85rem', color: 'var(--muted)', marginTop: '0.25rem', lineHeight: 1.4 }}>
            Share your unique code. When your friend places their first order, both of you receive ₹100 in your FoodZo wallet.
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div
            style={{
              padding: '0.5rem 1rem',
              backgroundColor: 'var(--bg)',
              border: '1.5px dashed var(--primary)',
              borderRadius: 'var(--radius-md)',
              fontWeight: 800,
              fontSize: '1.05rem',
              letterSpacing: '1px',
              color: 'var(--primary)',
            }}
          >
            {profile?.referral_code || 'FOODZO100'}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleCopyReferral}
            icon={copied ? <Check size={16} /> : <Copy size={16} />}
          >
            {copied ? 'Copied' : 'Copy'}
          </Button>
        </div>
      </Card>

      {/* Transaction History */}
      <Card style={{ padding: '1.25rem' }}>
        <h3 style={{ fontSize: '1.05rem', fontWeight: 800, margin: '0 0 1rem' }}>
          Wallet Transactions
        </h3>

        {wallet?.transactions?.length === 0 ? (
          <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--muted)', fontSize: '0.88rem' }}>
            No wallet transactions yet.
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {wallet?.transactions?.map((t) => {
              const isCredit = t.type === 'CREDIT';
              return (
                <div
                  key={t.id}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    padding: '0.75rem 0',
                    borderBottom: '1px solid var(--border)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    <div
                      style={{
                        width: 36,
                        height: 36,
                        borderRadius: '50%',
                        backgroundColor: isCredit ? 'rgba(27,166,114,0.1)' : 'rgba(229,72,77,0.1)',
                        color: isCredit ? 'var(--success)' : 'var(--danger)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      {isCredit ? <ArrowDownLeft size={18} /> : <ArrowUpRight size={18} />}
                    </div>

                    <div>
                      <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>{t.description}</div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                        {new Date(t.created_at).toLocaleString()}
                      </div>
                    </div>
                  </div>

                  <div
                    style={{
                      fontWeight: 800,
                      fontSize: '1rem',
                      color: isCredit ? 'var(--success)' : 'var(--ink)',
                    }}
                  >
                    {isCredit ? '+' : '-'}₹{t.amount}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      {/* Razorpay QR Code Top-up Modal */}
      <RazorpayQrModal
        isOpen={razorpayModalOpen}
        onClose={() => setRazorpayModalOpen(false)}
        amount={topUpAmount}
        onPaymentSuccess={() => {
          setRazorpayModalOpen(false);
          handleTopUp();
        }}
        isSubmitting={submitting}
      />
    </div>
  );
}
