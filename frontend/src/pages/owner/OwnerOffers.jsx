import React, { useState, useEffect } from 'react';
import {
  Plus, Tag, Trash2, Calendar, Check, Copy, Percent,
  DollarSign, TrendingUp, Users, Clock, AlertCircle, Eye, EyeOff, Edit2
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import Toggle from '../../components/ui/Toggle';
import api from '../../api';
import toast from 'react-hot-toast';

const DAYS_OF_WEEK = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

export default function OwnerOffers() {
  const [coupons, setCoupons] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingCoupon, setEditingCoupon] = useState(null);
  const [statusFilter, setStatusFilter] = useState('ALL'); // 'ALL' | 'ACTIVE' | 'SCHEDULED' | 'EXPIRED' | 'PAUSED'

  // Form State
  const [formData, setFormData] = useState({
    title: '',
    code: '',
    description: '',
    discount_type: 'PERCENT',
    value: '20',
    min_order: '199',
    max_discount: '100',
    valid_from: '',
    valid_to: '',
    usage_limit_total: '',
    usage_limit_per_user: '1',
    applicable_days: [],
    first_order_only: false,
    is_visible: true,
  });

  const openCreateCoupon = () => {
    setEditingCoupon(null);
    setFormData({
      title: '',
      code: '',
      description: '',
      discount_type: 'PERCENT',
      value: '20',
      min_order: '199',
      max_discount: '100',
      valid_from: '',
      valid_to: '',
      usage_limit_total: '',
      usage_limit_per_user: '1',
      applicable_days: [],
      first_order_only: false,
      is_visible: true,
    });
    setModalOpen(true);
  };

  const openEditCoupon = (c) => {
    setEditingCoupon(c);
    setFormData({
      title: c.title || '',
      code: c.code || '',
      description: c.description || '',
      discount_type: c.discount_type || 'PERCENT',
      value: String(c.value || ''),
      min_order: String(c.min_order || '0'),
      max_discount: String(c.max_discount || ''),
      valid_from: c.valid_from ? c.valid_from.slice(0, 10) : '',
      valid_to: c.valid_to ? c.valid_to.slice(0, 10) : '',
      usage_limit_total: String(c.usage_limit_total || ''),
      usage_limit_per_user: String(c.usage_limit_per_user || '1'),
      applicable_days: c.applicable_days || [],
      first_order_only: c.first_order_only || false,
      is_visible: c.is_visible ?? true,
    });
    setModalOpen(true);
  };

  const fetchCoupons = async () => {
    try {
      const res = await api.get('owner/coupons/');
      setCoupons(res.data);
    } catch {
      toast.error('Failed to load coupons');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCoupons();
  }, []);

  const getCouponStatus = (c) => {
    if (!c.is_active) return 'PAUSED';
    const now = new Date();
    if (c.valid_from && new Date(c.valid_from) > now) return 'SCHEDULED';
    if (c.valid_to && new Date(c.valid_to) < now) return 'EXPIRED';
    return 'ACTIVE';
  };

  const handleToggleActive = async (c) => {
    try {
      await api.patch(`owner/coupons/${c.id}/`, { is_active: !c.is_active });
      setCoupons((prev) =>
        prev.map((item) => (item.id === c.id ? { ...item, is_active: !item.is_active } : item))
      );
      toast.success(c.is_active ? 'Coupon paused' : 'Coupon activated');
    } catch {
      toast.error('Failed to toggle coupon status');
    }
  };

  const handleToggleDay = (day) => {
    setFormData((prev) => {
      const current = prev.applicable_days || [];
      const exists = current.includes(day);
      return {
        ...prev,
        applicable_days: exists ? current.filter((d) => d !== day) : [...current, day],
      };
    });
  };

  const handleSaveCoupon = async (e) => {
    e.preventDefault();
    const code = formData.code.trim().toUpperCase();
    if (!code || !formData.value) {
      toast.error('Please enter a coupon code and discount value');
      return;
    }

    const payload = {
      title: formData.title.trim(),
      code: code,
      description: formData.description.trim(),
      discount_type: formData.discount_type,
      value: Number(formData.value),
      min_order: Number(formData.min_order || 0),
      max_discount: formData.discount_type === 'PERCENT' && formData.max_discount ? Number(formData.max_discount) : null,
      valid_from: formData.valid_from ? new Date(formData.valid_from).toISOString() : null,
      valid_to: formData.valid_to ? new Date(formData.valid_to).toISOString() : null,
      usage_limit_total: formData.usage_limit_total ? Number(formData.usage_limit_total) : null,
      usage_limit_per_user: Number(formData.usage_limit_per_user || 1),
      applicable_days: formData.applicable_days,
      first_order_only: formData.first_order_only,
      is_visible: formData.is_visible,
      is_active: true,
    };

    try {
      if (editingCoupon) {
        await api.patch(`owner/coupons/${editingCoupon.id}/`, payload);
        toast.success('Promotional offer updated successfully!');
      } else {
        await api.post('owner/coupons/', payload);
        toast.success('Promotional coupon created successfully!');
      }
      setModalOpen(false);
      fetchCoupons();
      // Reset form
      setFormData({
        title: '',
        code: '',
        description: '',
        discount_type: 'PERCENT',
        value: '20',
        min_order: '199',
        max_discount: '100',
        valid_from: '',
        valid_to: '',
        usage_limit_total: '',
        usage_limit_per_user: '1',
        applicable_days: [],
        first_order_only: false,
        is_visible: true,
      });
    } catch (err) {
      const detail = err.response?.data?.code || err.response?.data?.value || err.response?.data?.detail || 'Failed to create coupon';
      toast.error(String(detail));
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Are you sure you want to delete this promotional coupon?')) return;
    try {
      await api.delete(`owner/coupons/${id}/`);
      setCoupons((prev) => prev.filter((c) => c.id !== id));
      toast.success('Coupon deleted');
    } catch {
      toast.error('Failed to delete coupon');
    }
  };

  const filteredCoupons = coupons.filter((c) => {
    if (statusFilter === 'ALL') return true;
    return getCouponStatus(c) === statusFilter;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Coupons & Special Offers</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Boost customer orders with restaurant-specific discounts, usage limits, and day rules.
          </p>
        </div>

        <Button variant="primary" icon={<Plus size={18} />} onClick={openCreateCoupon}>
          Create New Coupon
        </Button>
      </div>

      {/* Filter Tabs */}
      <div style={{ display: 'flex', gap: '0.5rem', overflowX: 'auto', paddingBottom: '0.25rem' }}>
        {['ALL', 'ACTIVE', 'SCHEDULED', 'EXPIRED', 'PAUSED'].map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            style={{
              padding: '0.45rem 0.9rem',
              borderRadius: 999,
              border: statusFilter === st ? '1.5px solid var(--primary)' : '1px solid var(--border)',
              backgroundColor: statusFilter === st ? 'rgba(255, 107, 53, 0.1)' : 'var(--surface)',
              color: statusFilter === st ? 'var(--primary)' : 'var(--muted)',
              fontWeight: statusFilter === st ? 700 : 500,
              fontSize: '0.82rem',
              cursor: 'pointer',
              whiteSpace: 'nowrap',
            }}
          >
            {st} ({st === 'ALL' ? coupons.length : coupons.filter((c) => getCouponStatus(c) === st).length})
          </button>
        ))}
      </div>

      {/* Coupons Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))', gap: '1rem' }}>
        {filteredCoupons.length === 0 ? (
          <Card style={{ padding: '3.5rem 1.5rem', textAlign: 'center', color: 'var(--muted)', gridColumn: '1 / -1' }}>
            <Tag size={36} color="var(--muted)" style={{ opacity: 0.4, margin: '0 auto 0.75rem' }} />
            <div style={{ fontWeight: 700, fontSize: '1rem', color: 'var(--ink)' }}>No coupons found</div>
            <p style={{ fontSize: '0.85rem', maxWidth: 400, margin: '0.35rem auto 1rem' }}>
              Create a targeted promotion to give diners a discount and drive kitchen volume.
            </p>
            <Button variant="primary" size="sm" icon={<Plus size={16} />} onClick={() => setModalOpen(true)}>
              Create Coupon
            </Button>
          </Card>
        ) : (
          filteredCoupons.map((c) => {
            const st = getCouponStatus(c);
            const statusColor =
              st === 'ACTIVE'
                ? 'var(--success)'
                : st === 'SCHEDULED'
                ? '#3B82F6'
                : st === 'EXPIRED'
                ? 'var(--danger)'
                : 'var(--muted)';

            return (
              <Card
                key={c.id}
                style={{
                  padding: '1.25rem',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  gap: '1rem',
                  borderTop: `4px solid ${statusColor}`,
                }}
              >
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.5rem' }}>
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <Tag size={16} color="var(--primary)" />
                        <span style={{ fontWeight: 800, fontSize: '1.15rem', letterSpacing: '0.5px' }}>{c.code}</span>
                      </div>
                      {c.title && (
                        <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--ink)', marginTop: '0.15rem' }}>
                          {c.title}
                        </div>
                      )}
                    </div>
                    <Badge variant={st === 'ACTIVE' ? 'success' : st === 'EXPIRED' ? 'danger' : 'muted'} size="sm">
                      {st}
                    </Badge>
                  </div>

                  <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: '0.4rem 0', lineHeight: 1.4 }}>
                    {c.description || (c.discount_type === 'PERCENT' ? `${c.value}% OFF on your entire order` : `FLAT ₹${c.value} OFF on order`)}
                  </p>

                  <div style={{ backgroundColor: 'var(--bg)', padding: '0.65rem 0.85rem', borderRadius: 'var(--radius-sm)', fontSize: '0.78rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: 'var(--muted)' }}>Discount:</span>
                      <strong>{c.discount_type === 'PERCENT' ? `${c.value}% (up to ₹${c.max_discount || 'No cap'})` : `₹${c.value} Flat`}</strong>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: 'var(--muted)' }}>Min Order:</span>
                      <strong>₹{c.min_order}</strong>
                    </div>
                    {c.applicable_days && c.applicable_days.length > 0 && (
                      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span style={{ color: 'var(--muted)' }}>Days:</span>
                        <strong style={{ fontSize: '0.72rem' }}>{c.applicable_days.join(', ')}</strong>
                      </div>
                    )}
                    {c.first_order_only && (
                      <div style={{ color: 'var(--warning)', fontWeight: 700, fontSize: '0.72rem' }}>
                        • First-time diners only
                      </div>
                    )}
                  </div>

                  {/* Usage Metrics */}
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', marginTop: '0.75rem', paddingTop: '0.5rem', borderTop: '1px dashed var(--border)' }}>
                    <div style={{ textAlign: 'center', backgroundColor: 'rgba(255, 107, 53, 0.05)', padding: '0.4rem', borderRadius: 'var(--radius-sm)' }}>
                      <div style={{ fontSize: '0.7rem', color: 'var(--muted)', fontWeight: 600 }}>REDEEMED</div>
                      <div style={{ fontWeight: 800, fontSize: '0.95rem', color: 'var(--primary)' }}>
                        {c.used_count || 0} {c.usage_limit_total ? `/ ${c.usage_limit_total}` : 'times'}
                      </div>
                    </div>
                    <div style={{ textAlign: 'center', backgroundColor: 'rgba(27, 166, 114, 0.05)', padding: '0.4rem', borderRadius: 'var(--radius-sm)' }}>
                      <div style={{ fontSize: '0.7rem', color: 'var(--muted)', fontWeight: 600 }}>SAVINGS GIVEN</div>
                      <div style={{ fontWeight: 800, fontSize: '0.95rem', color: 'var(--success)' }}>
                        ₹{Number(c.total_discount_given || 0).toFixed(0)}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Card Footer Actions */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                  <button
                    type="button"
                    onClick={() => handleToggleActive(c)}
                    style={{
                      border: 'none',
                      background: 'none',
                      fontSize: '0.78rem',
                      fontWeight: 700,
                      color: c.is_active ? 'var(--warning)' : 'var(--success)',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.3rem',
                    }}
                  >
                    {c.is_active ? <EyeOff size={14} /> : <Eye size={14} />}
                    <span>{c.is_active ? 'Pause Offer' : 'Resume Offer'}</span>
                  </button>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <button
                      type="button"
                      onClick={() => openEditCoupon(c)}
                      style={{
                        border: 'none',
                        background: 'none',
                        color: 'var(--muted)',
                        cursor: 'pointer',
                        padding: '0.3rem',
                        display: 'flex',
                        alignItems: 'center',
                      }}
                      title="Edit Coupon"
                    >
                      <Edit2 size={15} />
                    </button>

                    <button
                      type="button"
                      onClick={() => handleDelete(c.id)}
                      style={{
                        border: 'none',
                        background: 'none',
                        color: 'var(--danger)',
                        cursor: 'pointer',
                        padding: '0.3rem',
                        display: 'flex',
                        alignItems: 'center',
                      }}
                      title="Delete Coupon"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              </Card>
            );
          })
        )}
      </div>

      {/* CREATE / EDIT OFFER MODAL WITH LIVE PREVIEW */}
      {modalOpen && (
        <Modal
          isOpen={true}
          onClose={() => setModalOpen(false)}
          title={editingCoupon ? `Edit Coupon: ${editingCoupon.code}` : 'Create Restaurant Promotional Coupon'}
        >
          <form onSubmit={handleSaveCoupon} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Coupon Code *
                </label>
                <Input
                  placeholder="e.g. TASTY30"
                  value={formData.code}
                  onChange={(e) => setFormData({ ...formData, code: e.target.value.toUpperCase() })}
                  required
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Offer Title
                </label>
                <Input
                  placeholder="e.g. Weekend Delight"
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                />
              </div>
            </div>

            <div>
              <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                Description
              </label>
              <Input
                placeholder="e.g. 20% off on all curries and biryanis"
                value={formData.description}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Discount Type
                </label>
                <select
                  value={formData.discount_type}
                  onChange={(e) => setFormData({ ...formData, discount_type: e.target.value })}
                  style={{
                    width: '100%',
                    padding: '0.65rem',
                    borderRadius: 'var(--radius-md)',
                    border: '1px solid var(--border)',
                    backgroundColor: 'var(--surface)',
                    color: 'var(--ink)',
                    fontSize: '0.88rem',
                  }}
                >
                  <option value="PERCENT">Percentage (%)</option>
                  <option value="FLAT">Flat Cash (₹)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Value ({formData.discount_type === 'PERCENT' ? '%' : '₹'}) *
                </label>
                <Input
                  type="number"
                  min="1"
                  max={formData.discount_type === 'PERCENT' ? '100' : '5000'}
                  value={formData.value}
                  onChange={(e) => setFormData({ ...formData, value: e.target.value })}
                  required
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Max Discount (₹)
                </label>
                <Input
                  type="number"
                  placeholder="No limit"
                  disabled={formData.discount_type === 'FLAT'}
                  value={formData.max_discount}
                  onChange={(e) => setFormData({ ...formData, max_discount: e.target.value })}
                />
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Min Order Amount (₹)
                </label>
                <Input
                  type="number"
                  value={formData.min_order}
                  onChange={(e) => setFormData({ ...formData, min_order: e.target.value })}
                />
              </div>

              <div>
                <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.3rem' }}>
                  Total Usage Cap
                </label>
                <Input
                  type="number"
                  placeholder="Unlimited"
                  value={formData.usage_limit_total}
                  onChange={(e) => setFormData({ ...formData, usage_limit_total: e.target.value })}
                />
              </div>
            </div>

            {/* Applicable Days Selector */}
            <div>
              <label style={{ display: 'block', fontSize: '0.8rem', fontWeight: 700, marginBottom: '0.4rem' }}>
                Valid on Days (leave empty for every day)
              </label>
              <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                {DAYS_OF_WEEK.map((d) => {
                  const sel = formData.applicable_days.includes(d);
                  return (
                    <button
                      key={d}
                      type="button"
                      onClick={() => handleToggleDay(d)}
                      style={{
                        padding: '0.35rem 0.65rem',
                        borderRadius: 'var(--radius-sm)',
                        border: sel ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                        backgroundColor: sel ? 'rgba(255, 107, 53, 0.12)' : 'var(--surface)',
                        color: sel ? 'var(--primary)' : 'var(--muted)',
                        fontWeight: sel ? 700 : 500,
                        fontSize: '0.75rem',
                        cursor: 'pointer',
                      }}
                    >
                      {d.slice(0, 3)}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* First Order Only & Visibility Toggles */}
            <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', padding: '0.5rem 0' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.82rem', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={formData.first_order_only}
                  onChange={(e) => setFormData({ ...formData, first_order_only: e.target.checked })}
                />
                <span>First-time customers only</span>
              </label>

              <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.82rem', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={formData.is_visible}
                  onChange={(e) => setFormData({ ...formData, is_visible: e.target.checked })}
                />
                <span>Show in customer store offers sheet</span>
              </label>
            </div>

            {/* Live Customer Coupon Preview */}
            <div style={{ backgroundColor: 'var(--bg)', padding: '0.85rem', borderRadius: 'var(--radius-md)', border: '1px dashed var(--border)' }}>
              <div style={{ fontSize: '0.72rem', fontWeight: 800, color: 'var(--muted)', textTransform: 'uppercase', marginBottom: '0.4rem' }}>
                Diner Preview:
              </div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', backgroundColor: 'var(--surface)', padding: '0.65rem 0.85rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)' }}>
                <div>
                  <div style={{ fontWeight: 800, color: 'var(--primary)', fontSize: '0.95rem' }}>
                    {formData.code || 'CODE'}
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                    {formData.discount_type === 'PERCENT' ? `${formData.value}% OFF up to ₹${formData.max_discount || 100}` : `FLAT ₹${formData.value} OFF`} • Above ₹{formData.min_order}
                  </div>
                </div>
                <Badge variant="primary" size="sm">APPLY</Badge>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
              <Button variant="ghost" type="button" onClick={() => setModalOpen(false)}>
                Cancel
              </Button>
              <Button variant="primary" type="submit">
                Launch Offer
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
}
