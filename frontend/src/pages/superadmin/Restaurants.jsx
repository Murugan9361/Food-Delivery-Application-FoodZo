import React, { useState, useEffect } from 'react';
import { Store, Search, Filter, CheckCircle2, XCircle, AlertTriangle, RefreshCw, Edit3, UtensilsCrossed, Plus, Trash2, Power } from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Modal from '../../components/ui/Modal';
import Input from '../../components/ui/Input';
import api from '../../api';
import toast from 'react-hot-toast';

export default function Restaurants() {
  const [restaurants, setRestaurants] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  // Action Modal State
  const [actionModal, setActionModal] = useState({ open: false, type: '', restaurant: null });
  const [reason, setReason] = useState('');
  const [commissionVal, setCommissionVal] = useState('15');
  const [submitting, setSubmitting] = useState(false);

  // Product CRUD Modal State
  const [productModal, setProductModal] = useState({ open: false, restaurant: null });
  const [categories, setCategories] = useState([]);
  const [items, setItems] = useState([]);
  const [loadingProducts, setLoadingProducts] = useState(false);
  const [newCatName, setNewCatName] = useState('');
  const [newItemData, setNewItemData] = useState({
    name: '',
    price: '',
    category_id: '',
    image_url: '',
    is_veg: true,
  });
  const [productReason, setProductReason] = useState('');

  const fetchRestaurants = async () => {
    setLoading(true);
    try {
      let url = 'superadmin/restaurants/?page_size=30';
      if (search) url += `&search=${encodeURIComponent(search)}`;
      if (statusFilter) url += `&status=${statusFilter}`;
      const res = await api.get(url);
      setRestaurants(res.data.results || []);
    } catch {
      toast.error('Failed to load restaurants');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRestaurants();
  }, [search, statusFilter]);

  const handleAction = async () => {
    if (!reason.trim()) {
      toast.error('A non-empty reason is required for every admin action.');
      return;
    }
    setSubmitting(true);
    const { type, restaurant } = actionModal;
    try {
      if (type === 'APPROVE') {
        await api.post(`superadmin/restaurants/${restaurant.id}/approve/`, { reason });
        toast.success(`Approved ${restaurant.name}`);
      } else if (type === 'SUSPEND') {
        await api.post(`superadmin/restaurants/${restaurant.id}/suspend/`, { reason });
        toast.success(`Suspended ${restaurant.name}`);
      } else if (type === 'REACTIVATE') {
        await api.post(`superadmin/restaurants/${restaurant.id}/reactivate/`, { reason });
        toast.success(`Reactivated ${restaurant.name}`);
      } else if (type === 'COMMISSION') {
        await api.post(`superadmin/restaurants/${restaurant.id}/commission/`, {
          commission_percent: parseFloat(commissionVal),
          reason
        });
        toast.success(`Commission updated to ${commissionVal}%`);
      }
      setActionModal({ open: false, type: '', restaurant: null });
      setReason('');
      fetchRestaurants();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Action failed');
    } finally {
      setSubmitting(false);
    }
  };

  const openProductsModal = (restaurant) => {
    setProductModal({ open: true, restaurant });
    setProductReason('');
    fetchRestaurantProducts(restaurant.id);
  };

  const fetchRestaurantProducts = async (restaurantId) => {
    setLoadingProducts(true);
    try {
      const [catsRes, itemsRes] = await Promise.all([
        api.get(`superadmin/restaurants/${restaurantId}/categories/`),
        api.get(`superadmin/restaurants/${restaurantId}/items/`)
      ]);
      setCategories(catsRes.data || []);
      setItems(itemsRes.data || []);
    } catch {
      toast.error('Failed to load menu products.');
    } finally {
      setLoadingProducts(false);
    }
  };

  const handleCreateCategory = async () => {
    if (!newCatName.trim()) return toast.error('Category name required');
    if (!productReason.trim()) return toast.error('Audited reason required');
    try {
      await api.post(`superadmin/restaurants/${productModal.restaurant.id}/categories/`, {
        name: newCatName.trim(),
        reason: productReason.trim()
      });
      toast.success('Category created');
      setNewCatName('');
      fetchRestaurantProducts(productModal.restaurant.id);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to create category');
    }
  };

  const handleCreateItem = async () => {
    if (!newItemData.name.trim()) return toast.error('Dish name required');
    if (!newItemData.price || Number(newItemData.price) <= 0) return toast.error('Price must be greater than 0');
    if (!productReason.trim()) return toast.error('Audited reason required');

    try {
      await api.post(`superadmin/restaurants/${productModal.restaurant.id}/items/`, {
        name: newItemData.name.trim(),
        price: Number(newItemData.price),
        image_url: newItemData.image_url.trim(),
        menu_category: newItemData.category_id || null,
        is_veg: newItemData.is_veg,
        reason: productReason.trim()
      });
      toast.success('Dish created');
      setNewItemData({ name: '', price: '', category_id: '', image_url: '', is_veg: true });
      fetchRestaurantProducts(productModal.restaurant.id);
    } catch (err) {
      toast.error(err.response?.data?.detail || err.response?.data?.name || err.response?.data?.price || err.response?.data?.image_url || 'Failed to create item');
    }
  };

  const handleDeleteItem = async (itemId) => {
    const r = prompt('Reason for deleting product (audited):');
    if (!r || !r.trim()) return toast.error('Reason required');
    try {
      await api.delete(`superadmin/restaurants/${productModal.restaurant.id}/items/${itemId}/`, {
        data: { reason: r.trim() }
      });
      toast.success('Product deleted');
      fetchRestaurantProducts(productModal.restaurant.id);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete');
    }
  };

  const handleToggleItem = async (itemId) => {
    const r = prompt('Reason for availability change (audited):');
    if (!r || !r.trim()) return toast.error('Reason required');
    try {
      await api.post(`superadmin/restaurants/${productModal.restaurant.id}/items/${itemId}/toggle/`, {
        reason: r.trim()
      });
      toast.success('Availability toggled');
      fetchRestaurantProducts(productModal.restaurant.id);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to toggle');
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.5rem', fontWeight: 800, margin: 0 }}>Restaurant Partners</h1>
          <p style={{ margin: '0.2rem 0 0', color: 'var(--muted)', fontSize: '0.85rem' }}>
            Merchant verification, operational governance, and commission overrides
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <div style={{ position: 'relative' }}>
            <Search size={15} style={{ position: 'absolute', left: 10, top: 11, color: 'var(--muted)' }} />
            <input
              type="text"
              data-testid="sa-restaurants-search"
              aria-label="Search Restaurants"
              placeholder="Search partner..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{
                padding: '0.45rem 0.85rem 0.45rem 2rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                backgroundColor: 'var(--surface)',
                color: 'var(--ink)',
                fontSize: '0.85rem',
              }}
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{
              padding: '0.45rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--surface)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
            }}
          >
            <option value="">All Statuses</option>
            <option value="APPROVED">Approved</option>
            <option value="PENDING">Pending</option>
            <option value="SUSPENDED">Suspended</option>
          </select>

          <Button size="sm" variant="ghost" onClick={fetchRestaurants}>
            <RefreshCw size={15} />
          </Button>
        </div>
      </div>

      <Card style={{ padding: 0, overflow: 'hidden' }}>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem', textAlign: 'left' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--muted)', fontSize: '0.75rem' }}>
                <th style={{ padding: '0.75rem 1rem' }}>RESTAURANT</th>
                <th style={{ padding: '0.75rem 1rem' }}>OWNER</th>
                <th style={{ padding: '0.75rem 1rem' }}>STATUS</th>
                <th style={{ padding: '0.75rem 1rem' }}>CUISINE</th>
                <th style={{ padding: '0.75rem 1rem' }}>COMMISSION</th>
                <th style={{ padding: '0.75rem 1rem' }}>OPEN FOR ORDERS</th>
                <th style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>ACTIONS</th>
              </tr>
            </thead>
            <tbody>
              {restaurants.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--muted)' }}>
                    No restaurant partners found
                  </td>
                </tr>
              ) : (
                restaurants.map((r) => (
                  <tr key={r.id} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>
                      {r.name}
                      <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 400 }}>{r.address}</div>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>{r.owner || '—'}</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <Badge variant={r.approval_status === 'APPROVED' ? 'success' : r.approval_status === 'SUSPENDED' ? 'danger' : 'warning'}>
                        {r.approval_status}
                      </Badge>
                    </td>
                    <td style={{ padding: '0.75rem 1rem' }}>{r.cuisine}</td>
                    <td style={{ padding: '0.75rem 1rem', fontWeight: 700 }}>{r.commission_percent}%</td>
                    <td style={{ padding: '0.75rem 1rem' }}>
                      <span style={{ fontSize: '0.75rem', fontWeight: 700, color: r.is_accepting_orders ? '#10B981' : '#EF4444' }}>
                        {r.is_accepting_orders ? 'Online' : 'Paused'}
                      </span>
                    </td>
                    <td style={{ padding: '0.75rem 1rem', textAlign: 'right' }}>
                      <div style={{ display: 'flex', gap: '0.35rem', justifyContent: 'flex-end' }}>
                        {r.approval_status !== 'APPROVED' && (
                          <Button
                            size="sm"
                            variant="success"
                            data-testid="sa-restaurants-toggle-status"
                            aria-label="Approve Restaurant"
                            onClick={() => setActionModal({ open: true, type: 'APPROVE', restaurant: r })}
                          >
                            Approve
                          </Button>
                        )}
                        {r.approval_status === 'APPROVED' && (
                          <Button
                            size="sm"
                            variant="danger"
                            data-testid="sa-restaurants-toggle-status"
                            aria-label="Suspend Restaurant"
                            onClick={() => setActionModal({ open: true, type: 'SUSPEND', restaurant: r })}
                          >
                            Suspend
                          </Button>
                        )}
                        {r.approval_status === 'SUSPENDED' && (
                          <Button
                            size="sm"
                            variant="outline"
                            data-testid="sa-restaurants-toggle-status"
                            aria-label="Reactivate Restaurant"
                            onClick={() => setActionModal({ open: true, type: 'REACTIVATE', restaurant: r })}
                          >
                            Reactivate
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setCommissionVal(String(r.commission_percent));
                            setActionModal({ open: true, type: 'COMMISSION', restaurant: r });
                          }}
                        >
                          Commission
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          icon={<UtensilsCrossed size={12} />}
                          onClick={() => openProductsModal(r)}
                        >
                          Menu
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Action Modal */}
      <Modal
        isOpen={actionModal.open}
        onClose={() => setActionModal({ open: false, type: '', restaurant: null })}
        title={`Admin Action: ${actionModal.type} Restaurant`}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <div>
            Target: <strong>{actionModal.restaurant?.name}</strong>
          </div>

          {actionModal.type === 'COMMISSION' && (
            <div>
              <label style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 4, display: 'block' }}>
                Commission Percentage (0% - 40%)
              </label>
              <Input
                type="number"
                min="0"
                max="40"
                step="0.5"
                value={commissionVal}
                onChange={(e) => setCommissionVal(e.target.value)}
              />
            </div>
          )}

          <div>
            <label style={{ fontSize: '0.8rem', fontWeight: 700, marginBottom: 4, display: 'block' }}>
              Mandatory Admin Reason <span style={{ color: '#EF4444' }}>*</span>
            </label>
            <textarea
              rows={3}
              placeholder="State clear operational reason for audit trail..."
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              style={{
                width: '100%',
                padding: '0.5rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                backgroundColor: 'var(--bg)',
                color: 'var(--ink)',
                fontSize: '0.85rem',
              }}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
            <Button variant="ghost" onClick={() => setActionModal({ open: false, type: '', restaurant: null })}>
              Cancel
            </Button>
            <Button variant="primary" loading={submitting} onClick={handleAction}>
              Execute Action
            </Button>
          </div>
        </div>
      </Modal>

      {/* Product / Menu Management Modal (Super Admin Audited CRUD) */}
      <Modal
        isOpen={productModal.open}
        onClose={() => setProductModal({ open: false, restaurant: null })}
        title={`Menu & Product Catalog: ${productModal.restaurant?.name}`}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', maxHeight: '75vh', overflowY: 'auto' }}>
          <div>
            <label style={{ fontSize: '0.82rem', fontWeight: 700, display: 'block', marginBottom: '0.35rem' }}>
              Audited Reason for Product Changes <span style={{ color: '#EF4444' }}>*</span>:
            </label>
            <Input
              placeholder="Mandatory reason for administrative product modifications..."
              value={productReason}
              onChange={(e) => setProductReason(e.target.value)}
            />
          </div>

          {/* Create Category */}
          <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)' }}>
            <span style={{ fontSize: '0.8rem', fontWeight: 800 }}>Add Menu Category:</span>
            <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.4rem' }}>
              <Input
                placeholder="Category Name (e.g. Starters, Biryani)..."
                value={newCatName}
                onChange={(e) => setNewCatName(e.target.value)}
              />
              <Button size="sm" variant="primary" onClick={handleCreateCategory} disabled={!productReason.trim() || !newCatName.trim()}>
                Add
              </Button>
            </div>
          </div>

          {/* Create Dish Form */}
          <div style={{ padding: '0.75rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.8rem', fontWeight: 800 }}>Add New Dish / Menu Item:</span>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.5rem' }}>
              <Input
                placeholder="Dish Name..."
                value={newItemData.name}
                onChange={(e) => setNewItemData({ ...newItemData, name: e.target.value })}
              />
              <Input
                type="number"
                placeholder="Price (₹)..."
                value={newItemData.price}
                onChange={(e) => setNewItemData({ ...newItemData, price: e.target.value })}
              />
            </div>
            <div>
              <Input
                placeholder="Image URL (HTTP/HTTPS only)..."
                value={newItemData.image_url}
                onChange={(e) => setNewItemData({ ...newItemData, image_url: e.target.value })}
              />
              {newItemData.image_url && (
                <div style={{ marginTop: '0.35rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <img
                    src={newItemData.image_url}
                    alt="Preview"
                    style={{ width: 40, height: 40, objectFit: 'cover', borderRadius: 'var(--radius-sm)' }}
                    onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = 'https://placehold.co/80x80?text=Food'; }}
                  />
                  <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Live Image Preview</span>
                </div>
              )}
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <select
                value={newItemData.category_id}
                onChange={(e) => setNewItemData({ ...newItemData, category_id: e.target.value })}
                style={{ padding: '0.4rem', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border)', fontSize: '0.8rem' }}
              >
                <option value="">Select Category (Optional)</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
              <Button size="sm" variant="primary" onClick={handleCreateItem} disabled={!productReason.trim() || !newItemData.name.trim() || !newItemData.price}>
                Create Dish
              </Button>
            </div>
          </div>

          {/* Existing Products List */}
          <div>
            <div style={{ fontSize: '0.8rem', fontWeight: 800, marginBottom: '0.5rem', color: 'var(--muted)', textTransform: 'uppercase' }}>
              Current Catalog ({items.length} items):
            </div>
            {loadingProducts ? (
              <p style={{ color: 'var(--muted)', fontSize: '0.8rem' }}>Loading catalog...</p>
            ) : items.length === 0 ? (
              <p style={{ color: 'var(--muted)', fontSize: '0.8rem' }}>No products listed for this restaurant.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {items.map((it) => (
                  <div
                    key={it.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.5rem 0.75rem',
                      borderRadius: 'var(--radius-sm)',
                      backgroundColor: 'var(--surface)',
                      border: '1px solid var(--border)',
                      fontSize: '0.82rem',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      {it.image_url ? (
                        <img
                          src={it.image_url}
                          alt={it.name}
                          style={{ width: 32, height: 32, objectFit: 'cover', borderRadius: 'var(--radius-sm)' }}
                          onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = 'https://placehold.co/60x60?text=Food'; }}
                        />
                      ) : (
                        <div style={{ width: 32, height: 32, borderRadius: 'var(--radius-sm)', backgroundColor: 'var(--bg)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                          🍲
                        </div>
                      )}
                      <div>
                        <span style={{ fontWeight: 700 }}>{it.name}</span>
                        <span style={{ color: 'var(--muted)', marginLeft: 8 }}>₹{it.price}</span>
                      </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                      <button
                        type="button"
                        onClick={() => handleToggleItem(it.id)}
                        style={{
                          background: 'none',
                          border: 'none',
                          cursor: 'pointer',
                          color: it.is_available ? 'var(--success)' : 'var(--muted)',
                          fontSize: '0.75rem',
                          fontWeight: 700,
                        }}
                      >
                        {it.is_available ? 'IN STOCK' : 'OUT OF STOCK'}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteItem(it.id)}
                        style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--danger)', padding: '0.2rem' }}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
