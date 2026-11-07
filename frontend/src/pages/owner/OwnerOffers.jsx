import React, { useState, useEffect } from 'react';
import { Plus, Tag, Trash2, Calendar } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function OwnerOffers() {
  const [coupons, setCoupons] = useState([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [formData, setFormData] = useState({
    code: '',
    description: '',
    discount_type: 'PERCENT',
    value: '',
    min_order: '199',
    max_discount: '100',
    first_order_only: false,
  });

  const fetchCoupons = async () => {
    try {
      const res = await api.get('owner/coupons/');
      setCoupons(res.data);
    } catch {
      toast.error('Failed to load coupons');
    }
  };

  useEffect(() => {
    fetchCoupons();
  }, []);

  const handleCreateCoupon = async (e) => {
    e.preventDefault();
    if (!formData.code.trim() || !formData.value) return;

    try {
      await api.post('owner/coupons/', {
        code: formData.code.trim().toUpperCase(),
        description: formData.description,
        discount_type: formData.discount_type,
        value: Number(formData.value),
        min_order: Number(formData.min_order || 0),
        max_discount: formData.max_discount ? Number(formData.max_discount) : null,
        first_order_only: formData.first_order_only,
      });
      toast.success('Promotional coupon created!');
      setModalOpen(false);
      fetchCoupons();
    } catch (err) {
      toast.error(err.response?.data?.code || 'Failed to create coupon');
    }
  };

  const handleDeleteCoupon = async (id) => {
    if (!window.confirm('Delete this promotional coupon?')) return;
    try {
      await api.delete(`owner/coupons/${id}/`);
      setCoupons(coupons.filter((c) => c.id !== id));
      toast.success('Coupon removed');
    } catch {
      toast.error('Failed to delete coupon');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Promotions & Coupons</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Run discounts specifically for your store to attract new customers and drive order volume.
          </p>
        </div>

        <Button variant="primary" icon={<Plus size={18} />} onClick={() => setModalOpen(true)}>
          Create New Offer
        </Button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: '1rem' }}>
        {coupons.length === 0 ? (
          <Card style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)', gridColumn: '1 / -1' }}>
            No custom offers created yet. Click "+ Create New Offer" to run your first discount.
          </Card>
        ) : (
          coupons.map((c) => (
            <Card key={c.id} style={{ padding: '1.25rem', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Tag size={18} color="var(--primary)" />
                    <span style={{ fontWeight: 800, fontSize: '1.1rem', letterSpacing: '0.5px' }}>{c.code}</span>
                  </div>
                  <Badge variant={c.is_active ? 'success' : 'muted'}>
                    {c.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                </div>

                <p style={{ fontSize: '0.85rem', color: 'var(--muted)', margin: '0.5rem 0', lineHeight: 1.4 }}>
                  {c.description || `${c.value}${c.discount_type === 'PERCENT' ? '% OFF' : '₹ FLAT OFF'} on your order`}
                </p>

                <div style={{ fontSize: '0.8rem', color: 'var(--ink)', backgroundColor: 'var(--bg)', padding: '0.5rem', borderRadius: 'var(--radius-sm)' }}>
                  <div>Min Order Value: <strong>₹{c.min_order}</strong></div>
                  {c.max_discount && <div>Max Discount Cap: <strong>₹{c.max_discount}</strong></div>}
                  {c.first_order_only && <div style={{ color: 'var(--warning)', fontWeight: 600 }}>First order only</div>}
                </div>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '1rem' }}>
                <button
                  type="button"
                  onClick={() => handleDeleteCoupon(c.id)}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: 'var(--danger)',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4,
                    fontSize: '0.8rem',
                  }}
                >
                  <Trash2 size={16} /> Delete
                </button>
              </div>
            </Card>
          ))
        )}
      </div>

      {/* Modal */}
      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title="Create Store Promotion">
        <form onSubmit={handleCreateCoupon} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Coupon Code *
            </label>
            <Input
              placeholder="e.g. SPECIAL20"
              value={formData.code}
              onChange={(e) => setFormData({ ...formData, code: e.target.value })}
              required
            />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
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
                <option value="FLAT">Flat Amount (₹)</option>
              </select>
            </div>

            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Discount Value *
              </label>
              <Input
                type="number"
                placeholder={formData.discount_type === 'PERCENT' ? '20' : '50'}
                value={formData.value}
                onChange={(e) => setFormData({ ...formData, value: e.target.value })}
                required
              />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Min Order (₹)
              </label>
              <Input
                type="number"
                placeholder="200"
                value={formData.min_order}
                onChange={(e) => setFormData({ ...formData, min_order: e.target.value })}
              />
            </div>

            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Max Discount (₹)
              </label>
              <Input
                type="number"
                placeholder="100"
                value={formData.max_discount}
                onChange={(e) => setFormData({ ...formData, max_discount: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Description
            </label>
            <Input
              placeholder="e.g. 20% OFF on weekend feasts"
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
            <Button variant="outline" type="button" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button variant="primary" type="submit">Publish Offer</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
