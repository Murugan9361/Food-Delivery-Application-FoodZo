import React, { useState, useEffect } from 'react';
import {
  Plus, Search, Flame, Edit2, Trash2, Check,
  ChevronRight, Sparkles, Image, ToggleLeft, ToggleRight
} from 'lucide-react';
import Card from '../../components/ui/Card';
import Button from '../../components/ui/Button';
import Badge from '../../components/ui/Badge';
import Input from '../../components/ui/Input';
import Drawer from '../../components/ui/Drawer';
import Modal from '../../components/ui/Modal';
import api from '../../api';
import toast from 'react-hot-toast';

export default function OwnerMenu() {
  const [categories, setCategories] = useState([]);
  const [items, setItems] = useState([]);
  const [selectedCategory, setSelectedCategory] = useState(null);
  const [filterFoodType, setFilterFoodType] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);

  // Add Category Modal
  const [newCatModal, setNewCatModal] = useState(false);
  const [newCatName, setNewCatName] = useState('');

  // Add / Edit Item Drawer
  const [itemDrawerOpen, setItemDrawerOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);

  // Form State
  const [formData, setFormData] = useState({
    name: '',
    category_id: '',
    description: '',
    price: '',
    food_type: 'VEG',
    spice_level: 0,
    prep_time_min: 15,
    image_url: '',
    is_bestseller: false,
    variants: [],
    addons: [],
  });

  const fetchData = async () => {
    try {
      const [catsRes, itemsRes] = await Promise.all([
        api.get('owner/categories/'),
        api.get('owner/items/'),
      ]);
      setCategories(catsRes.data);
      setItems(itemsRes.data);
    } catch {
      toast.error('Failed to load menu data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    if (!newCatName.trim()) return;
    try {
      const res = await api.post('owner/categories/', { name: newCatName.trim() });
      setCategories([...categories, res.data]);
      setNewCatName('');
      setNewCatModal(false);
      toast.success('Category created!');
    } catch (err) {
      toast.error(err.response?.data?.name || 'Failed to create category');
    }
  };

  const handleDeleteCategory = async (catId, catName, e) => {
    e.stopPropagation();
    if (!window.confirm(`Delete category "${catName}"? Dishes inside will become uncategorized.`)) return;
    try {
      await api.delete(`owner/categories/${catId}/`);
      setCategories((prev) => prev.filter((c) => c.id !== catId));
      if (selectedCategory === catId) setSelectedCategory(null);
      fetchData();
      toast.success(`Category "${catName}" deleted`);
    } catch {
      toast.error('Failed to delete category');
    }
  };

  const handleToggleItemStock = async (itemId) => {
    try {
      const res = await api.post(`owner/items/${itemId}/toggle/`);
      setItems((prev) =>
        prev.map((it) => (it.id === itemId ? { ...it, is_available: res.data.is_available } : it))
      );
      toast.success(res.data.is_available ? 'Item marked In Stock' : 'Item marked Sold Out');
    } catch {
      toast.error('Failed to toggle stock');
    }
  };

  const handleDeleteItem = async (itemId) => {
    if (!window.confirm('Are you sure you want to delete this menu item?')) return;
    try {
      await api.delete(`owner/items/${itemId}/`);
      setItems((prev) => prev.filter((it) => it.id !== itemId));
      toast.success('Item deleted');
    } catch {
      toast.error('Failed to delete item');
    }
  };

  const openCreateDrawer = () => {
    setEditingItem(null);
    setFormData({
      name: '',
      category_id: categories[0]?.id || '',
      description: '',
      price: '',
      food_type: 'VEG',
      spice_level: 0,
      prep_time_min: 15,
      image_url: '',
      is_bestseller: false,
      variants: [],
      addons: [],
    });
    setItemDrawerOpen(true);
  };

  const openEditDrawer = (item) => {
    setEditingItem(item);
    setFormData({
      name: item.name || '',
      category_id: item.menu_category || categories[0]?.id || '',
      description: item.description || '',
      price: item.price || '',
      food_type: item.food_type || (item.is_veg ? 'VEG' : 'NON_VEG'),
      spice_level: item.spice_level || 0,
      prep_time_min: item.prep_time_min || 15,
      image_url: item.image_url || '',
      is_bestseller: item.is_bestseller || false,
      variants: item.variants ? item.variants.map((v) => ({ name: v.name, price: v.price })) : [],
      addons: [],
    });
    setItemDrawerOpen(true);
  };

  const handleSaveItem = async (e) => {
    e.preventDefault();
    if (!formData.name.trim() || !formData.price) {
      toast.error('Name and base price are required');
      return;
    }

    try {
      const payload = {
        name: formData.name.trim(),
        menu_category: formData.category_id || null,
        description: formData.description,
        price: Number(formData.price),
        food_type: formData.food_type,
        is_veg: formData.food_type === 'VEG',
        spice_level: Number(formData.spice_level),
        prep_time_min: Number(formData.prep_time_min),
        image_url: formData.image_url,
        is_bestseller: formData.is_bestseller,
        variants: formData.variants,
      };

      if (editingItem) {
        await api.patch(`owner/items/${editingItem.id}/`, payload);
        toast.success('Dish updated successfully!');
      } else {
        await api.post('owner/items/', payload);
        toast.success('New dish added to menu!');
      }

      setItemDrawerOpen(false);
      fetchData();
    } catch (err) {
      toast.error('Failed to save dish');
    }
  };

  // Add Variant helper
  const addVariant = () => {
    setFormData({
      ...formData,
      variants: [...formData.variants, { name: '', price: '' }],
    });
  };

  const updateVariant = (index, field, value) => {
    const updated = [...formData.variants];
    updated[index][field] = value;
    setFormData({ ...formData, variants: updated });
  };

  const removeVariant = (index) => {
    setFormData({
      ...formData,
      variants: formData.variants.filter((_, i) => i !== index),
    });
  };

  // Filter items
  const filteredItems = items.filter((item) => {
    if (selectedCategory && item.menu_category !== selectedCategory) return false;
    if (filterFoodType !== 'ALL' && item.food_type !== filterFoodType) return false;
    if (searchQuery && !item.name.toLowerCase().includes(searchQuery.toLowerCase())) return false;
    return true;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Header Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h2 style={{ fontSize: '1.4rem', fontWeight: 800, margin: 0 }}>Menu Management</h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Configure dishes, categories, portion variants, and add-on customizers.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem' }}>
          <Button variant="outline" onClick={() => setNewCatModal(true)}>
            + Add Category
          </Button>
          <Button variant="primary" icon={<Plus size={18} />} onClick={openCreateDrawer}>
            Add New Dish
          </Button>
        </div>
      </div>

      {/* Categories Tabs & Filters */}
      <div style={{ display: 'flex', gap: '1.5rem', alignItems: 'flex-start' }}>
        {/* Category List Sidebar */}
        <div style={{ width: 220, flexShrink: 0 }} className="hide-mobile">
          <Card style={{ padding: '0.75rem' }}>
            <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--muted)', padding: '0.5rem 0.75rem' }}>
              CATEGORIES ({categories.length})
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
              <button
                type="button"
                onClick={() => setSelectedCategory(null)}
                style={{
                  textAlign: 'left',
                  padding: '0.6rem 0.75rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: selectedCategory === null ? 'rgba(255,107,53,0.1)' : 'transparent',
                  color: selectedCategory === null ? 'var(--primary)' : 'var(--ink)',
                  fontWeight: selectedCategory === null ? 700 : 500,
                  fontSize: '0.88rem',
                  cursor: 'pointer',
                  display: 'flex',
                  justifyContent: 'space-between',
                }}
              >
                <span>All Categories</span>
                <span>{items.length}</span>
              </button>

              {categories.map((c) => {
                const count = items.filter((it) => it.menu_category === c.id).length;
                return (
                  <div
                    key={c.id}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      borderRadius: 'var(--radius-sm)',
                      backgroundColor: selectedCategory === c.id ? 'rgba(255,107,53,0.1)' : 'transparent',
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedCategory(c.id)}
                      style={{
                        flex: 1,
                        textAlign: 'left',
                        padding: '0.6rem 0.75rem',
                        border: 'none',
                        background: 'none',
                        color: selectedCategory === c.id ? 'var(--primary)' : 'var(--ink)',
                        fontWeight: selectedCategory === c.id ? 700 : 500,
                        fontSize: '0.88rem',
                        cursor: 'pointer',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        overflow: 'hidden',
                      }}
                    >
                      <span style={{ textOverflow: 'ellipsis', overflow: 'hidden', whiteSpace: 'nowrap' }}>{c.name}</span>
                      <span style={{ color: 'var(--muted)', fontSize: '0.8rem' }}>{count}</span>
                    </button>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteCategory(c.id, c.name, e)}
                      title={`Delete category ${c.name}`}
                      style={{
                        background: 'none',
                        border: 'none',
                        color: 'var(--muted)',
                        padding: '0.4rem',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                      }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                );
              })}
            </div>
          </Card>
        </div>

        {/* Dish Catalog Grid */}
        <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {/* Search and Food Type Filter Bar */}
          <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
            <div style={{ flex: 1, minWidth: 200 }}>
              <Input
                placeholder="Search menu items..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                icon={<Search size={16} />}
              />
            </div>

            <div style={{ display: 'flex', gap: '0.4rem', backgroundColor: 'var(--surface)', padding: '0.25rem', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
              {['ALL', 'VEG', 'NON_VEG', 'EGG'].map((type) => (
                <button
                  key={type}
                  type="button"
                  onClick={() => setFilterFoodType(type)}
                  style={{
                    padding: '0.4rem 0.8rem',
                    borderRadius: 'var(--radius-sm)',
                    border: 'none',
                    backgroundColor: filterFoodType === type ? 'var(--primary)' : 'transparent',
                    color: filterFoodType === type ? '#fff' : 'var(--muted)',
                    fontWeight: 600,
                    fontSize: '0.8rem',
                    cursor: 'pointer',
                  }}
                >
                  {type === 'ALL' ? 'All' : type === 'VEG' ? '🟢 Veg' : type === 'NON_VEG' ? '🔴 Non-Veg' : '🟡 Egg'}
                </button>
              ))}
            </div>
          </div>

          {/* Dishes List */}
          {filteredItems.length === 0 ? (
            <Card style={{ padding: '3rem', textAlign: 'center', color: 'var(--muted)' }}>
              No dishes found matching your filters.
            </Card>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '1rem' }}>
              {filteredItems.map((item) => (
                <Card
                  key={item.id}
                  style={{
                    padding: '1rem',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'space-between',
                    opacity: item.is_available ? 1 : 0.65,
                    border: item.is_available ? '1px solid var(--border)' : '1px dashed var(--danger)',
                  }}
                >
                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem', marginBottom: '0.5rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                        <span
                          style={{
                            width: 14,
                            height: 14,
                            border: `2px solid ${item.food_type === 'VEG' ? '#1BA672' : '#E5484D'}`,
                            display: 'inline-flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            borderRadius: 2,
                          }}
                        >
                          <span
                            style={{
                              width: 6,
                              height: 6,
                              borderRadius: '50%',
                              backgroundColor: item.food_type === 'VEG' ? '#1BA672' : '#E5484D',
                            }}
                          />
                        </span>
                        <span style={{ fontWeight: 700, fontSize: '0.98rem' }}>{item.name}</span>
                      </div>

                      {item.is_bestseller && (
                        <Badge variant="warning">Bestseller</Badge>
                      )}
                    </div>

                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginBottom: '0.6rem', lineHeight: 1.4, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
                      {item.description || 'No description added.'}
                    </div>

                    {item.variants && item.variants.length > 0 && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', marginBottom: '0.5rem' }}>
                        {item.variants.map((v) => (
                          <span key={v.id} style={{ fontSize: '0.72rem', backgroundColor: 'var(--bg)', padding: '2px 6px', borderRadius: 4, border: '1px solid var(--border)' }}>
                            {v.name}: ₹{v.price}
                          </span>
                        ))}
                      </div>
                    )}

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                      <span style={{ fontSize: '1.1rem', fontWeight: 800, color: 'var(--ink)' }}>
                        ₹{item.price}
                      </span>
                      {item.spice_level > 0 && (
                        <span style={{ color: 'var(--danger)', fontSize: '0.8rem', display: 'flex', alignItems: 'center' }}>
                          {'🌶️'.repeat(item.spice_level)}
                        </span>
                      )}
                    </div>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                    {/* Stock Switch */}
                    <button
                      type="button"
                      onClick={() => handleToggleItemStock(item.id)}
                      style={{
                        background: 'none',
                        border: 'none',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.4rem',
                        fontSize: '0.8rem',
                        fontWeight: 600,
                        color: item.is_available ? 'var(--success)' : 'var(--danger)',
                      }}
                    >
                      {item.is_available ? <ToggleRight size={22} /> : <ToggleLeft size={22} />}
                      <span>{item.is_available ? 'In Stock' : 'Sold Out'}</span>
                    </button>

                    <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                      <button
                        type="button"
                        onClick={() => openEditDrawer(item)}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: 'var(--muted)',
                          cursor: 'pointer',
                          padding: 4,
                          display: 'flex',
                          alignItems: 'center',
                        }}
                        title="Edit Dish"
                      >
                        <Edit2 size={16} />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteItem(item.id)}
                        style={{
                          background: 'none',
                          border: 'none',
                          color: 'var(--danger)',
                          cursor: 'pointer',
                          padding: 4,
                          display: 'flex',
                          alignItems: 'center',
                        }}
                        title="Delete Dish"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Add Category Modal */}
      <Modal isOpen={newCatModal} onClose={() => setNewCatModal(false)} title="Add Menu Category">
        <form onSubmit={handleCreateCategory} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Category Name
            </label>
            <Input
              placeholder="e.g. Tandoori Specials, Beverages, Rolls"
              value={newCatName}
              onChange={(e) => setNewCatName(e.target.value)}
              autoFocus
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem' }}>
            <Button variant="outline" type="button" onClick={() => setNewCatModal(false)}>Cancel</Button>
            <Button variant="primary" type="submit">Create Category</Button>
          </div>
        </form>
      </Modal>

      {/* Add / Edit Dish Drawer */}
      <Drawer
        isOpen={itemDrawerOpen}
        onClose={() => setItemDrawerOpen(false)}
        title={editingItem ? 'Edit Dish' : 'Add New Dish'}
      >
        <form onSubmit={handleSaveItem} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Dish Name *
            </label>
            <Input
              placeholder="e.g. Paneer Butter Masala"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              required
            />
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Category
              </label>
              <select
                value={formData.category_id}
                onChange={(e) => setFormData({ ...formData, category_id: e.target.value })}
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
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Food Type
              </label>
              <select
                value={formData.food_type}
                onChange={(e) => setFormData({ ...formData, food_type: e.target.value })}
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
                <option value="VEG">🟢 Veg</option>
                <option value="NON_VEG">🔴 Non-Veg</option>
                <option value="EGG">🟡 Egg</option>
              </select>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Base Price (₹) *
              </label>
              <Input
                type="number"
                placeholder="250"
                value={formData.price}
                onChange={(e) => setFormData({ ...formData, price: e.target.value })}
                required
              />
            </div>

            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Prep Time (Min)
              </label>
              <Input
                type="number"
                placeholder="20"
                value={formData.prep_time_min}
                onChange={(e) => setFormData({ ...formData, prep_time_min: e.target.value })}
              />
            </div>
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Description
            </label>
            <textarea
              rows={3}
              placeholder="Fresh cottage cheese simmered in rich tomato gravy..."
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              style={{
                width: '100%',
                padding: '0.65rem',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)',
                backgroundColor: 'var(--surface)',
                color: 'var(--ink)',
                fontSize: '0.88rem',
                fontFamily: 'inherit',
                resize: 'vertical',
              }}
            />
          </div>

          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Image URL (HTTP/HTTPS only)
            </label>
            <Input
              placeholder="https://images.unsplash.com/..."
              value={formData.image_url}
              onChange={(e) => setFormData({ ...formData, image_url: e.target.value })}
            />
            {formData.image_url && (
              <div style={{ marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.5rem', backgroundColor: 'var(--bg)', borderRadius: 'var(--radius-md)', border: '1px solid var(--border)' }}>
                <img
                  src={formData.image_url}
                  alt="Preview"
                  style={{ width: 50, height: 50, objectFit: 'cover', borderRadius: 'var(--radius-sm)' }}
                  onError={(e) => {
                    e.currentTarget.onerror = null;
                    e.currentTarget.src = 'https://placehold.co/100x100?text=Food+Item';
                  }}
                />
                <span style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                  {formData.image_url.startsWith('https://') || formData.image_url.startsWith('http://') ? 'Image preview' : '⚠️ URL must start with http:// or https://'}
                </span>
              </div>
            )}
          </div>

          {/* Portion Variants Builder */}
          <div style={{ borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
              <span style={{ fontSize: '0.88rem', fontWeight: 700 }}>Portion Variants (Optional)</span>
              <button
                type="button"
                onClick={addVariant}
                style={{ background: 'none', border: 'none', color: 'var(--primary)', fontWeight: 600, fontSize: '0.82rem', cursor: 'pointer' }}
              >
                + Add Portion
              </button>
            </div>

            {formData.variants.map((v, idx) => (
              <div key={idx} style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.5rem' }}>
                <Input
                  placeholder="e.g. Half, Full, Large"
                  value={v.name}
                  onChange={(e) => updateVariant(idx, 'name', e.target.value)}
                  style={{ flex: 2 }}
                />
                <Input
                  type="number"
                  placeholder="Price"
                  value={v.price}
                  onChange={(e) => updateVariant(idx, 'price', e.target.value)}
                  style={{ flex: 1 }}
                />
                <button
                  type="button"
                  onClick={() => removeVariant(idx)}
                  style={{ background: 'none', border: 'none', color: 'var(--danger)', cursor: 'pointer' }}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <input
              type="checkbox"
              id="bestseller-check"
              checked={formData.is_bestseller}
              onChange={(e) => setFormData({ ...formData, is_bestseller: e.target.checked })}
            />
            <label htmlFor="bestseller-check" style={{ fontSize: '0.88rem', fontWeight: 600, cursor: 'pointer' }}>
              Mark as Bestseller / Must-Try ⭐
            </label>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1rem' }}>
            <Button variant="outline" type="button" onClick={() => setItemDrawerOpen(false)}>Cancel</Button>
            <Button variant="primary" type="submit">Save Dish</Button>
          </div>
        </form>
      </Drawer>
    </div>
  );
}
