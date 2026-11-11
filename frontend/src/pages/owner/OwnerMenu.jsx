import React, { useState, useEffect, useMemo } from 'react';
import {
  Plus, Search, Flame, Edit2, Trash2, Check,
  ChevronRight, Sparkles, Image, ToggleLeft, ToggleRight,
  Clock, AlertCircle, X, Filter, CheckCircle2,
  FolderPlus, Edit3, UtensilsCrossed, Layers, CheckSquare, Eye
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
  const [filterAvailability, setFilterAvailability] = useState('ALL');
  const [filterBestsellerOnly, setFilterBestsellerOnly] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(true);

  // Category Modal State (Add or Edit)
  const [categoryModal, setCategoryModal] = useState({ open: false, mode: 'create', category: null });
  const [categoryNameInput, setCategoryNameInput] = useState('');

  // Add / Edit Item Drawer State
  const [itemDrawerOpen, setItemDrawerOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [savingItem, setSavingItem] = useState(false);

  // Delete Dish Modal State
  const [deleteItemModal, setDeleteItemModal] = useState({ open: false, item: null });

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
  });

  const fetchData = async () => {
    try {
      const [catsRes, itemsRes] = await Promise.all([
        api.get('owner/categories/'),
        api.get('owner/items/'),
      ]);
      setCategories(catsRes.data || []);
      setItems(itemsRes.data || []);
    } catch {
      toast.error('Failed to load menu data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Category Handlers
  const openCreateCategoryModal = () => {
    setCategoryModal({ open: true, mode: 'create', category: null });
    setCategoryNameInput('');
  };

  const openEditCategoryModal = (cat) => {
    setCategoryModal({ open: true, mode: 'edit', category: cat });
    setCategoryNameInput(cat.name);
  };

  const handleSaveCategory = async (e) => {
    e.preventDefault();
    const name = categoryNameInput.trim();
    if (!name) {
      toast.error('Category name is required');
      return;
    }

    try {
      if (categoryModal.mode === 'create') {
        const res = await api.post('owner/categories/', { name });
        setCategories((prev) => [...prev, res.data]);
        toast.success(`Category "${name}" created!`);
      } else {
        const res = await api.patch(`owner/categories/${categoryModal.category.id}/`, { name });
        setCategories((prev) => prev.map((c) => (c.id === categoryModal.category.id ? res.data : c)));
        toast.success(`Category renamed to "${name}"!`);
      }
      setCategoryModal({ open: false, mode: 'create', category: null });
      setCategoryNameInput('');
    } catch (err) {
      toast.error(err.response?.data?.name || err.response?.data?.detail || 'Failed to save category');
    }
  };

  const handleDeleteCategory = async (catId, catName) => {
    if (!window.confirm(`Delete category "${catName}"? Dishes inside will become uncategorized.`)) return;
    try {
      await api.delete(`owner/categories/${catId}/`);
      setCategories((prev) => prev.filter((c) => c.id !== catId));
      if (selectedCategory === catId) setSelectedCategory(null);
      fetchData();
      toast.success(`Category "${catName}" deleted`);
      setCategoryModal({ open: false, mode: 'create', category: null });
    } catch {
      toast.error('Failed to delete category');
    }
  };

  // Dish Stock Toggle
  const handleToggleItemStock = async (itemId) => {
    const target = items.find((it) => it.id === itemId);
    const newStatus = target ? !target.is_available : true;

    // Optimistic UI update
    setItems((prev) =>
      prev.map((it) => (it.id === itemId ? { ...it, is_available: newStatus } : it))
    );

    try {
      const res = await api.post(`owner/items/${itemId}/toggle/`);
      setItems((prev) =>
        prev.map((it) => (it.id === itemId ? { ...it, is_available: res.data.is_available } : it))
      );
      toast.success(res.data.is_available ? 'Dish marked In Stock' : 'Dish marked Sold Out');
    } catch {
      // Revert on failure
      setItems((prev) =>
        prev.map((it) => (it.id === itemId ? { ...it, is_available: !newStatus } : it))
      );
      toast.error('Failed to toggle stock status');
    }
  };

  // Bulk Availability Handlers
  const handleBulkAvailability = async (isAvailable) => {
    const targetItems = filteredItems;
    if (targetItems.length === 0) {
      toast.error('No dishes match current filters');
      return;
    }

    const ids = targetItems.map((it) => it.id);
    try {
      await api.post('owner/items/bulk-availability/', {
        ids,
        is_available: isAvailable,
      });
      setItems((prev) =>
        prev.map((it) => (ids.includes(it.id) ? { ...it, is_available: isAvailable } : it))
      );
      toast.success(
        isAvailable
          ? `Marked ${ids.length} dish${ids.length > 1 ? 'es' : ''} In Stock`
          : `Marked ${ids.length} dish${ids.length > 1 ? 'es' : ''} Sold Out`
      );
    } catch {
      toast.error('Failed to perform bulk stock update');
    }
  };

  // Delete Dish Handlers
  const confirmDeleteItem = async () => {
    const item = deleteItemModal.item;
    if (!item) return;

    try {
      await api.delete(`owner/items/${item.id}/`);
      setItems((prev) => prev.filter((it) => it.id !== item.id));
      toast.success(`"${item.name}" deleted from menu`);
      setDeleteItemModal({ open: false, item: null });
    } catch {
      toast.error('Failed to delete dish');
    }
  };

  // Drawer Open Handlers
  const openCreateDrawer = () => {
    setEditingItem(null);
    setFormData({
      name: '',
      category_id: selectedCategory || (categories[0]?.id ? String(categories[0].id) : ''),
      description: '',
      price: '',
      food_type: 'VEG',
      spice_level: 0,
      prep_time_min: 15,
      image_url: '',
      is_bestseller: false,
      variants: [],
    });
    setItemDrawerOpen(true);
  };

  const openEditDrawer = (item) => {
    setEditingItem(item);
    setFormData({
      name: item.name || '',
      category_id: item.menu_category ? String(item.menu_category) : '',
      description: item.description || '',
      price: item.price ? String(item.price) : '',
      food_type: item.food_type || (item.is_veg ? 'VEG' : 'NON_VEG'),
      spice_level: item.spice_level !== undefined ? item.spice_level : 0,
      prep_time_min: item.prep_time_min || 15,
      image_url: item.image_url || '',
      is_bestseller: !!item.is_bestseller,
      variants: item.variants ? item.variants.map((v) => ({ name: v.name, price: String(v.price) })) : [],
    });
    setItemDrawerOpen(true);
  };

  const handleSaveItem = async (e) => {
    e.preventDefault();
    if (!formData.name.trim()) {
      toast.error('Dish name is required');
      return;
    }
    const numPrice = Number(formData.price);
    if (!formData.price || isNaN(numPrice) || numPrice <= 0) {
      toast.error('Valid base price greater than 0 is required');
      return;
    }

    setSavingItem(true);
    try {
      const payload = {
        name: formData.name.trim(),
        menu_category: formData.category_id ? Number(formData.category_id) : null,
        description: formData.description.trim(),
        price: numPrice,
        food_type: formData.food_type,
        is_veg: formData.food_type === 'VEG',
        spice_level: Number(formData.spice_level) || 0,
        prep_time_min: Number(formData.prep_time_min) || 15,
        image_url: formData.image_url ? formData.image_url.trim() : '',
        is_bestseller: !!formData.is_bestseller,
        variants: formData.variants
          .filter((v) => v.name.trim() && v.price && Number(v.price) > 0)
          .map((v) => ({ name: v.name.trim(), price: Number(v.price) })),
      };

      if (editingItem) {
        const res = await api.patch(`owner/items/${editingItem.id}/`, payload);
        setItems((prev) => prev.map((it) => (it.id === editingItem.id ? res.data : it)));
        toast.success(`Dish "${payload.name}" updated successfully!`);
      } else {
        const res = await api.post('owner/items/', payload);
        setItems((prev) => [res.data, ...prev]);
        toast.success(`Dish "${payload.name}" added to menu!`);
      }

      setItemDrawerOpen(false);
      fetchData();
    } catch (err) {
      const errDetail =
        err.response?.data?.name?.[0] ||
        err.response?.data?.price?.[0] ||
        err.response?.data?.image_url?.[0] ||
        err.response?.data?.detail ||
        'Failed to save dish';
      toast.error(errDetail);
    } finally {
      setSavingItem(false);
    }
  };

  // Variants Builder Handlers
  const addVariant = () => {
    setFormData((prev) => ({
      ...prev,
      variants: [...prev.variants, { name: '', price: '' }],
    }));
  };

  const updateVariant = (index, field, value) => {
    const updated = [...formData.variants];
    updated[index][field] = value;
    setFormData((prev) => ({ ...prev, variants: updated }));
  };

  const removeVariant = (index) => {
    setFormData((prev) => ({
      ...prev,
      variants: prev.variants.filter((_, i) => i !== index),
    }));
  };

  // Filtered Items
  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      // Category filter
      if (selectedCategory !== null) {
        if (selectedCategory === 'uncategorized') {
          if (item.menu_category) return false;
        } else if (item.menu_category !== selectedCategory) {
          return false;
        }
      }
      // Food type filter
      if (filterFoodType !== 'ALL' && item.food_type !== filterFoodType) {
        return false;
      }
      // Availability filter
      if (filterAvailability === 'IN_STOCK' && !item.is_available) return false;
      if (filterAvailability === 'SOLD_OUT' && item.is_available) return false;
      // Bestseller filter
      if (filterBestsellerOnly && !item.is_bestseller) return false;
      // Search Query
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase().trim();
        const nameMatch = item.name?.toLowerCase().includes(q);
        const descMatch = item.description?.toLowerCase().includes(q);
        const catMatch = item.category?.toLowerCase().includes(q);
        if (!nameMatch && !descMatch && !catMatch) return false;
      }
      return true;
    });
  }, [items, selectedCategory, filterFoodType, filterAvailability, filterBestsellerOnly, searchQuery]);

  // Statistics
  const totalCount = items.length;
  const inStockCount = items.filter((it) => it.is_available).length;
  const soldOutCount = items.filter((it) => !it.is_available).length;
  const bestsellerCount = items.filter((it) => it.is_bestseller).length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* Top Header Bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <h2 style={{ fontSize: '1.45rem', fontWeight: 800, margin: 0, color: 'var(--ink)' }}>
              Menu Catalog
            </h2>
            <Badge variant="primary" size="sm">
              {totalCount} Dishes
            </Badge>
          </div>
          <p style={{ color: 'var(--muted)', fontSize: '0.85rem', margin: '0.2rem 0 0' }}>
            Configure dishes, categories, portion pricing, stock availability, and addons.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
          <Button
            variant="outline"
            icon={<FolderPlus size={16} />}
            onClick={openCreateCategoryModal}
          >
            + Add Category
          </Button>
          <Button
            variant="primary"
            icon={<Plus size={18} />}
            onClick={openCreateDrawer}
          >
            Add New Dish
          </Button>
        </div>
      </div>

      {/* Metrics & Quick Status Bar */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
          gap: '0.75rem',
        }}
      >
        <Card style={{ padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 'var(--radius-sm)',
              backgroundColor: 'rgba(255,107,53,0.1)',
              color: 'var(--primary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <UtensilsCrossed size={18} />
          </div>
          <div>
            <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>
              Total Dishes
            </div>
            <div style={{ fontSize: '1.15rem', fontWeight: 800 }}>{totalCount}</div>
          </div>
        </Card>

        <Card style={{ padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 'var(--radius-sm)',
              backgroundColor: 'rgba(34,197,94,0.12)',
              color: '#16a34a',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <CheckCircle2 size={18} />
          </div>
          <div>
            <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>
              In Stock
            </div>
            <div style={{ fontSize: '1.15rem', fontWeight: 800, color: '#16a34a' }}>{inStockCount}</div>
          </div>
        </Card>

        <Card style={{ padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 'var(--radius-sm)',
              backgroundColor: 'rgba(239,68,68,0.12)',
              color: '#dc2626',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <AlertCircle size={18} />
          </div>
          <div>
            <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>
              Sold Out
            </div>
            <div style={{ fontSize: '1.15rem', fontWeight: 800, color: '#dc2626' }}>{soldOutCount}</div>
          </div>
        </Card>

        <Card style={{ padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 'var(--radius-sm)',
              backgroundColor: 'rgba(234,179,8,0.15)',
              color: '#ca8a04',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Sparkles size={18} />
          </div>
          <div>
            <div style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 700, textTransform: 'uppercase' }}>
              Bestsellers
            </div>
            <div style={{ fontSize: '1.15rem', fontWeight: 800, color: '#ca8a04' }}>{bestsellerCount}</div>
          </div>
        </Card>
      </div>

      {/* Responsive Category Pills Bar */}
      <Card style={{ padding: '0.6rem 0.85rem' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '0.75rem',
            overflowX: 'auto',
            paddingBottom: '0.2rem',
          }}
        >
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexShrink: 0 }}>
            {/* All Categories Pill */}
            <button
              type="button"
              onClick={() => setSelectedCategory(null)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.4rem',
                padding: '0.45rem 0.9rem',
                borderRadius: 'var(--radius-pill)',
                border: 'none',
                backgroundColor: selectedCategory === null ? 'var(--primary)' : 'var(--bg)',
                color: selectedCategory === null ? '#fff' : 'var(--ink)',
                fontWeight: selectedCategory === null ? 700 : 500,
                fontSize: '0.82rem',
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              <span>All Categories</span>
              <span
                style={{
                  backgroundColor: selectedCategory === null ? 'rgba(255,255,255,0.25)' : 'var(--surface)',
                  padding: '1px 6px',
                  borderRadius: 10,
                  fontSize: '0.72rem',
                }}
              >
                {totalCount}
              </span>
            </button>

            {/* Individual Categories */}
            {categories.map((c) => {
              const count = items.filter((it) => it.menu_category === c.id).length;
              const isSelected = selectedCategory === c.id;
              return (
                <div
                  key={c.id}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    backgroundColor: isSelected ? 'var(--primary)' : 'var(--bg)',
                    borderRadius: 'var(--radius-pill)',
                    padding: '2px 4px 2px 8px',
                    transition: 'all 0.15s ease',
                  }}
                >
                  <button
                    type="button"
                    onClick={() => setSelectedCategory(c.id)}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.4rem',
                      border: 'none',
                      background: 'none',
                      color: isSelected ? '#fff' : 'var(--ink)',
                      fontWeight: isSelected ? 700 : 500,
                      fontSize: '0.82rem',
                      cursor: 'pointer',
                      padding: '0.35rem 0.4rem',
                    }}
                  >
                    <span>{c.name}</span>
                    <span
                      style={{
                        backgroundColor: isSelected ? 'rgba(255,255,255,0.25)' : 'var(--surface)',
                        padding: '1px 6px',
                        borderRadius: 10,
                        fontSize: '0.72rem',
                      }}
                    >
                      {count}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      openEditCategoryModal(c);
                    }}
                    title={`Edit ${c.name}`}
                    style={{
                      background: 'none',
                      border: 'none',
                      color: isSelected ? '#fff' : 'var(--muted)',
                      cursor: 'pointer',
                      padding: '3px',
                      display: 'flex',
                      alignItems: 'center',
                      borderRadius: '50%',
                      opacity: 0.8,
                    }}
                  >
                    <Edit3 size={13} />
                  </button>
                </div>
              );
            })}
          </div>

          <div style={{ flexShrink: 0 }}>
            <Button
              size="sm"
              variant="outline"
              icon={<FolderPlus size={14} />}
              onClick={openCreateCategoryModal}
            >
              + Category
            </Button>
          </div>
        </div>
      </Card>

      {/* Search, Filter & Quick Action Toolbar */}
      <div
        style={{
          display: 'flex',
          gap: '0.75rem',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        {/* Search Input */}
        <div style={{ flex: '1 1 260px' }}>
          <Input
            placeholder="Search dishes by name or description..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            icon={<Search size={16} />}
          />
        </div>

        {/* Filter Controls */}
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'center' }}>
          {/* Food Type Segmented Pills */}
          <div
            style={{
              display: 'flex',
              gap: '0.25rem',
              backgroundColor: 'var(--surface)',
              padding: '0.2rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
            }}
          >
            {[
              { id: 'ALL', label: 'All' },
              { id: 'VEG', label: '🟢 Veg' },
              { id: 'NON_VEG', label: '🔴 Non-Veg' },
              { id: 'EGG', label: '🟡 Egg' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setFilterFoodType(t.id)}
                style={{
                  padding: '0.35rem 0.7rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: filterFoodType === t.id ? 'var(--primary)' : 'transparent',
                  color: filterFoodType === t.id ? '#fff' : 'var(--muted)',
                  fontWeight: 600,
                  fontSize: '0.78rem',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Availability Segmented */}
          <div
            style={{
              display: 'flex',
              gap: '0.25rem',
              backgroundColor: 'var(--surface)',
              padding: '0.2rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
            }}
          >
            {[
              { id: 'ALL', label: 'All Stock' },
              { id: 'IN_STOCK', label: 'In Stock' },
              { id: 'SOLD_OUT', label: 'Sold Out' },
            ].map((st) => (
              <button
                key={st.id}
                type="button"
                onClick={() => setFilterAvailability(st.id)}
                style={{
                  padding: '0.35rem 0.65rem',
                  borderRadius: 'var(--radius-sm)',
                  border: 'none',
                  backgroundColor: filterAvailability === st.id ? 'var(--ink)' : 'transparent',
                  color: filterAvailability === st.id ? 'var(--surface)' : 'var(--muted)',
                  fontWeight: 600,
                  fontSize: '0.78rem',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                {st.label}
              </button>
            ))}
          </div>

          {/* Bestseller Toggle */}
          <button
            type="button"
            onClick={() => setFilterBestsellerOnly(!filterBestsellerOnly)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.35rem',
              padding: '0.45rem 0.75rem',
              borderRadius: 'var(--radius-md)',
              border: filterBestsellerOnly ? '1px solid #eab308' : '1px solid var(--border)',
              backgroundColor: filterBestsellerOnly ? 'rgba(234,179,8,0.15)' : 'var(--surface)',
              color: filterBestsellerOnly ? '#ca8a04' : 'var(--ink)',
              fontWeight: 600,
              fontSize: '0.78rem',
              cursor: 'pointer',
            }}
          >
            <Sparkles size={14} color={filterBestsellerOnly ? '#ca8a04' : 'var(--muted)'} />
            <span>Bestsellers</span>
          </button>

          {/* Bulk Availability Dropdown / Actions */}
          <div style={{ display: 'flex', gap: '0.35rem' }}>
            <Button
              size="sm"
              variant="outline"
              title="Mark all matching dishes as In Stock"
              onClick={() => handleBulkAvailability(true)}
              style={{ fontSize: '0.75rem', padding: '0.4rem 0.6rem' }}
            >
              All In Stock
            </Button>
            <Button
              size="sm"
              variant="outline"
              title="Mark all matching dishes as Sold Out"
              onClick={() => handleBulkAvailability(false)}
              style={{ fontSize: '0.75rem', padding: '0.4rem 0.6rem' }}
            >
              All Sold Out
            </Button>
          </div>
        </div>
      </div>

      {/* Main Dishes Catalog Cards Grid (Super Admin Card Experience) */}
      {loading ? (
        <Card style={{ padding: '3.5rem', textAlign: 'center', color: 'var(--muted)' }}>
          Loading menu catalog...
        </Card>
      ) : filteredItems.length === 0 ? (
        <Card style={{ padding: '3.5rem', textAlign: 'center', color: 'var(--muted)' }}>
          <div style={{ fontSize: '2.5rem', marginBottom: '0.5rem' }}>🍽️</div>
          <div style={{ fontWeight: 700, fontSize: '1.05rem', color: 'var(--ink)', marginBottom: '0.3rem' }}>
            No dishes found matching your filters
          </div>
          <p style={{ fontSize: '0.85rem', margin: '0 0 1rem' }}>
            Try adjusting your search query, food type, or category selection.
          </p>
          <Button variant="primary" icon={<Plus size={16} />} onClick={openCreateDrawer}>
            Add New Dish
          </Button>
        </Card>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(290px, 1fr))',
            gap: '1.25rem',
          }}
        >
          {filteredItems.map((item) => {
            const isVeg = item.food_type === 'VEG';
            const isEgg = item.food_type === 'EGG';
            const isNonVeg = item.food_type === 'NON_VEG';
            const typeColor = isVeg ? '#16a34a' : isEgg ? '#ca8a04' : '#dc2626';
            const typeLabel = isVeg ? 'VEG' : isEgg ? 'EGG' : 'NON-VEG';

            return (
              <Card
                key={item.id}
                hoverLift
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  borderRadius: 'var(--radius-md)',
                  border: item.is_available ? '1px solid var(--border)' : '1px dashed #ef4444',
                  position: 'relative',
                  overflow: 'hidden',
                  opacity: item.is_available ? 1 : 0.85,
                  backgroundColor: 'var(--surface)',
                }}
              >
                <div>
                  {/* Media Banner Image Header */}
                  <div
                    style={{
                      height: 155,
                      width: '100%',
                      position: 'relative',
                      backgroundColor: 'var(--bg)',
                      overflow: 'hidden',
                    }}
                  >
                    {item.image_url ? (
                      <img
                        src={item.image_url}
                        alt={item.name}
                        style={{
                          width: '100%',
                          height: '100%',
                          objectFit: 'cover',
                          transition: 'transform 0.25s ease',
                          filter: !item.is_available ? 'grayscale(80%)' : 'none',
                        }}
                        onError={(e) => {
                          e.currentTarget.onerror = null;
                          e.currentTarget.src = 'https://placehold.co/400x260?text=Food+Item';
                        }}
                      />
                    ) : (
                      <div
                        style={{
                          width: '100%',
                          height: '100%',
                          display: 'flex',
                          flexDirection: 'column',
                          alignItems: 'center',
                          justifyContent: 'center',
                          backgroundColor: 'rgba(255,107,53,0.06)',
                          color: 'var(--muted)',
                        }}
                      >
                        <UtensilsCrossed size={36} style={{ opacity: 0.5 }} />
                        <span style={{ fontSize: '0.75rem', marginTop: 4 }}>No Photo</span>
                      </div>
                    )}

                    {/* Food Type Badge (Top Left Overlay) */}
                    <div
                      style={{
                        position: 'absolute',
                        top: 8,
                        left: 8,
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '4px',
                        backgroundColor: 'rgba(255,255,255,0.92)',
                        backdropFilter: 'blur(4px)',
                        padding: '3px 7px',
                        borderRadius: 4,
                        boxShadow: '0 2px 4px rgba(0,0,0,0.1)',
                      }}
                    >
                      <span
                        style={{
                          width: 12,
                          height: 12,
                          border: `2px solid ${typeColor}`,
                          display: 'inline-flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          borderRadius: 2,
                        }}
                      >
                        <span
                          style={{
                            width: 5,
                            height: 5,
                            borderRadius: '50%',
                            backgroundColor: typeColor,
                          }}
                        />
                      </span>
                      <span style={{ fontSize: '0.68rem', fontWeight: 800, color: typeColor }}>
                        {typeLabel}
                      </span>
                    </div>

                    {/* Badges (Top Right Overlay) */}
                    <div
                      style={{
                        position: 'absolute',
                        top: 8,
                        right: 8,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 4,
                        alignItems: 'flex-end',
                      }}
                    >
                      {item.is_bestseller && (
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '3px',
                            backgroundColor: '#eab308',
                            color: '#713f12',
                            fontSize: '0.68rem',
                            fontWeight: 800,
                            padding: '3px 8px',
                            borderRadius: 'var(--radius-pill)',
                            boxShadow: '0 2px 4px rgba(0,0,0,0.12)',
                          }}
                        >
                          <Sparkles size={11} /> BESTSELLER
                        </span>
                      )}

                      {item.prep_time_min > 0 && (
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: '3px',
                            backgroundColor: 'rgba(0,0,0,0.65)',
                            backdropFilter: 'blur(4px)',
                            color: '#fff',
                            fontSize: '0.68rem',
                            fontWeight: 600,
                            padding: '2px 6px',
                            borderRadius: 'var(--radius-pill)',
                          }}
                        >
                          <Clock size={11} /> {item.prep_time_min}m
                        </span>
                      )}
                    </div>

                    {/* Category Tag (Bottom Left Overlay) */}
                    {item.category && (
                      <div
                        style={{
                          position: 'absolute',
                          bottom: 8,
                          left: 8,
                          backgroundColor: 'rgba(0,0,0,0.65)',
                          backdropFilter: 'blur(4px)',
                          color: '#fff',
                          fontSize: '0.7rem',
                          fontWeight: 600,
                          padding: '2px 8px',
                          borderRadius: 4,
                        }}
                      >
                        {item.category}
                      </div>
                    )}

                    {/* Out of Stock Overlay Banner */}
                    {!item.is_available && (
                      <div
                        style={{
                          position: 'absolute',
                          inset: 0,
                          backgroundColor: 'rgba(0,0,0,0.55)',
                          backdropFilter: 'blur(2px)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                        }}
                      >
                        <span
                          style={{
                            backgroundColor: '#dc2626',
                            color: '#fff',
                            fontWeight: 800,
                            fontSize: '0.78rem',
                            padding: '4px 12px',
                            borderRadius: 'var(--radius-pill)',
                            letterSpacing: '0.5px',
                            boxShadow: '0 2px 8px rgba(0,0,0,0.3)',
                          }}
                        >
                          OUT OF STOCK
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Card Body */}
                  <div style={{ padding: '0.9rem' }}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'flex-start',
                        gap: '0.5rem',
                        marginBottom: '0.35rem',
                      }}
                    >
                      <h3
                        style={{
                          fontSize: '1rem',
                          fontWeight: 700,
                          margin: 0,
                          color: 'var(--ink)',
                          lineHeight: 1.3,
                        }}
                      >
                        {item.name}
                      </h3>
                      <span
                        style={{
                          fontSize: '1.15rem',
                          fontWeight: 800,
                          color: 'var(--primary)',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        ₹{item.price}
                      </span>
                    </div>

                    {/* Spice Level & Prep time indicator */}
                    {item.spice_level > 0 && (
                      <div style={{ display: 'flex', alignItems: 'center', gap: '4px', marginBottom: '0.4rem' }}>
                        <span style={{ fontSize: '0.8rem' }}>
                          {'🌶️'.repeat(Math.min(item.spice_level, 3))}
                        </span>
                        <span style={{ fontSize: '0.72rem', color: '#dc2626', fontWeight: 600 }}>
                          {item.spice_level === 1
                            ? 'Mild'
                            : item.spice_level === 2
                            ? 'Medium Spice'
                            : 'Hot & Spicy'}
                        </span>
                      </div>
                    )}

                    {/* Description */}
                    <p
                      style={{
                        fontSize: '0.82rem',
                        color: 'var(--muted)',
                        margin: '0 0 0.6rem 0',
                        lineHeight: 1.4,
                        display: '-webkit-box',
                        WebkitLineClamp: 2,
                        WebkitBoxOrient: 'vertical',
                        overflow: 'hidden',
                        minHeight: '2.3em',
                      }}
                    >
                      {item.description || 'No special description provided.'}
                    </p>

                    {/* Portion Variants Pills */}
                    {item.variants && item.variants.length > 0 && (
                      <div style={{ marginBottom: '0.6rem' }}>
                        <div
                          style={{
                            fontSize: '0.7rem',
                            fontWeight: 700,
                            color: 'var(--muted)',
                            textTransform: 'uppercase',
                            marginBottom: '0.25rem',
                          }}
                        >
                          Portions:
                        </div>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                          {item.variants.map((v, idx) => (
                            <span
                              key={v.id || idx}
                              style={{
                                fontSize: '0.72rem',
                                backgroundColor: 'var(--bg)',
                                color: 'var(--ink)',
                                padding: '2px 7px',
                                borderRadius: 4,
                                border: '1px solid var(--border)',
                                fontWeight: 500,
                              }}
                            >
                              {v.name}: <strong>₹{v.price}</strong>
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Add-ons count preview */}
                    {item.addon_groups && item.addon_groups.length > 0 && (
                      <div
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          fontSize: '0.72rem',
                          color: 'var(--primary)',
                          backgroundColor: 'rgba(255,107,53,0.08)',
                          padding: '2px 8px',
                          borderRadius: 4,
                          marginBottom: '0.4rem',
                          fontWeight: 600,
                        }}
                      >
                        <Layers size={12} />
                        <span>
                          {item.addon_groups.length} Add-on Group
                          {item.addon_groups.length > 1 ? 's' : ''} (
                          {item.addon_groups.reduce((acc, g) => acc + (g.addons?.length || 0), 0)} options)
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Card Action Footer */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '0.65rem 0.9rem',
                    backgroundColor: 'var(--bg)',
                    borderTop: '1px solid var(--border)',
                  }}
                >
                  {/* Stock Availability Toggle Switch */}
                  <button
                    type="button"
                    onClick={() => handleToggleItemStock(item.id)}
                    style={{
                      background: 'none',
                      border: 'none',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.35rem',
                      fontSize: '0.78rem',
                      fontWeight: 700,
                      color: item.is_available ? '#16a34a' : '#dc2626',
                      padding: 0,
                    }}
                  >
                    {item.is_available ? (
                      <ToggleRight size={22} color="#16a34a" />
                    ) : (
                      <ToggleLeft size={22} color="#dc2626" />
                    )}
                    <span>{item.is_available ? 'IN STOCK' : 'OUT OF STOCK'}</span>
                  </button>

                  {/* Edit and Delete Actions */}
                  <div style={{ display: 'flex', gap: '0.35rem', alignItems: 'center' }}>
                    <button
                      type="button"
                      onClick={() => openEditDrawer(item)}
                      title="Edit dish details"
                      style={{
                        backgroundColor: 'var(--surface)',
                        border: '1px solid var(--border)',
                        color: 'var(--ink)',
                        borderRadius: 'var(--radius-sm)',
                        padding: '0.35rem 0.6rem',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                        fontSize: '0.75rem',
                        fontWeight: 600,
                        transition: 'all 0.15s ease',
                      }}
                    >
                      <Edit2 size={13} />
                      <span>Edit</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setDeleteItemModal({ open: true, item })}
                      title="Delete dish"
                      style={{
                        backgroundColor: 'var(--surface)',
                        border: '1px solid var(--border)',
                        color: '#dc2626',
                        borderRadius: 'var(--radius-sm)',
                        padding: '0.35rem 0.5rem',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        fontSize: '0.75rem',
                        transition: 'all 0.15s ease',
                      }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Category Create / Edit Modal */}
      <Modal
        isOpen={categoryModal.open}
        onClose={() => setCategoryModal({ open: false, mode: 'create', category: null })}
        title={categoryModal.mode === 'create' ? 'Add Menu Category' : `Edit Category: ${categoryModal.category?.name}`}
      >
        <form onSubmit={handleSaveCategory} style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.35rem' }}>
              Category Name *
            </label>
            <Input
              placeholder="e.g. Starters, Tandoori, Biryani, Beverages"
              value={categoryNameInput}
              onChange={(e) => setCategoryNameInput(e.target.value)}
              autoFocus
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.5rem' }}>
            {categoryModal.mode === 'edit' && categoryModal.category ? (
              <Button
                variant="outline"
                type="button"
                style={{ color: '#dc2626', borderColor: '#ef4444' }}
                onClick={() => handleDeleteCategory(categoryModal.category.id, categoryModal.category.name)}
              >
                Delete Category
              </Button>
            ) : <div />}

            <div style={{ display: 'flex', gap: '0.75rem' }}>
              <Button
                variant="outline"
                type="button"
                onClick={() => setCategoryModal({ open: false, mode: 'create', category: null })}
              >
                Cancel
              </Button>
              <Button variant="primary" type="submit">
                {categoryModal.mode === 'create' ? 'Create Category' : 'Save Changes'}
              </Button>
            </div>
          </div>
        </form>
      </Modal>

      {/* Delete Dish Confirmation Modal */}
      <Modal
        isOpen={deleteItemModal.open}
        onClose={() => setDeleteItemModal({ open: false, item: null })}
        title="Delete Menu Dish"
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', padding: '0.5rem 0' }}>
          <p style={{ fontSize: '0.9rem', color: 'var(--ink)', margin: 0 }}>
            Are you sure you want to permanently remove <strong>"{deleteItemModal.item?.name}"</strong> from your restaurant catalog?
          </p>
          <div
            style={{
              padding: '0.75rem',
              backgroundColor: 'rgba(239,68,68,0.08)',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid rgba(239,68,68,0.2)',
              fontSize: '0.8rem',
              color: '#dc2626',
            }}
          >
            ⚠️ Any existing past orders will retain history, but new customers will no longer be able to order this dish.
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '0.5rem' }}>
            <Button
              variant="outline"
              type="button"
              onClick={() => setDeleteItemModal({ open: false, item: null })}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              style={{ backgroundColor: '#dc2626' }}
              onClick={confirmDeleteItem}
            >
              Yes, Delete Dish
            </Button>
          </div>
        </div>
      </Modal>

      {/* Add / Edit Dish Drawer */}
      <Drawer
        isOpen={itemDrawerOpen}
        onClose={() => setItemDrawerOpen(false)}
        title={editingItem ? `Edit Dish: ${editingItem.name}` : 'Add New Dish'}
      >
        <form onSubmit={handleSaveItem} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {/* Dish Name */}
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Dish Name *
            </label>
            <Input
              placeholder="e.g. Paneer Butter Masala, Chicken Dum Biryani"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              required
            />
          </div>

          {/* Category & Food Type */}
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
                <option value="">Uncategorized</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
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
                <option value="VEG">🟢 Pure Veg</option>
                <option value="NON_VEG">🔴 Non-Veg</option>
                <option value="EGG">🟡 Contains Egg</option>
              </select>
            </div>
          </div>

          {/* Price & Prep Time */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
            <div>
              <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
                Base Price (₹) *
              </label>
              <Input
                type="number"
                step="0.01"
                placeholder="e.g. 180"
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
                placeholder="15"
                value={formData.prep_time_min}
                onChange={(e) => setFormData({ ...formData, prep_time_min: e.target.value })}
              />
            </div>
          </div>

          {/* Spice Level Selector */}
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Spice Level
            </label>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              {[
                { level: 0, label: 'None' },
                { level: 1, label: '🌶️ Mild' },
                { level: 2, label: '🌶️🌶️ Medium' },
                { level: 3, label: '🌶️🌶️🌶️ Hot' },
              ].map((sp) => (
                <button
                  key={sp.level}
                  type="button"
                  onClick={() => setFormData({ ...formData, spice_level: sp.level })}
                  style={{
                    flex: 1,
                    padding: '0.45rem',
                    borderRadius: 'var(--radius-sm)',
                    border: formData.spice_level === sp.level ? '1px solid #ef4444' : '1px solid var(--border)',
                    backgroundColor: formData.spice_level === sp.level ? 'rgba(239,68,68,0.1)' : 'var(--surface)',
                    color: formData.spice_level === sp.level ? '#dc2626' : 'var(--ink)',
                    fontWeight: 600,
                    fontSize: '0.78rem',
                    cursor: 'pointer',
                  }}
                >
                  {sp.label}
                </button>
              ))}
            </div>
          </div>

          {/* Description */}
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Dish Description
            </label>
            <textarea
              rows={3}
              placeholder="Fresh cottage cheese simmered in rich creamy tomato and butter gravy..."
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

          {/* Image URL with live preview */}
          <div>
            <label style={{ fontSize: '0.85rem', fontWeight: 600, display: 'block', marginBottom: '0.3rem' }}>
              Dish Image URL (HTTP/HTTPS)
            </label>
            <Input
              placeholder="https://images.unsplash.com/photo-..."
              value={formData.image_url}
              onChange={(e) => setFormData({ ...formData, image_url: e.target.value })}
            />
            {formData.image_url ? (
              <div
                style={{
                  marginTop: '0.5rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.75rem',
                  padding: '0.5rem',
                  backgroundColor: 'var(--bg)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border)',
                }}
              >
                <img
                  src={formData.image_url}
                  alt="Preview"
                  style={{ width: 60, height: 60, objectFit: 'cover', borderRadius: 'var(--radius-sm)' }}
                  onError={(e) => {
                    e.currentTarget.onerror = null;
                    e.currentTarget.src = 'https://placehold.co/120x120?text=Food+Item';
                  }}
                />
                <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                  <span style={{ fontSize: '0.78rem', fontWeight: 600 }}>Live Image Preview</span>
                  <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
                    {formData.image_url.startsWith('https://') || formData.image_url.startsWith('http://')
                      ? 'Valid web URL'
                      : '⚠️ URL must start with http:// or https://'}
                  </span>
                </div>
              </div>
            ) : null}
          </div>

          {/* Portion Variants Builder */}
          <div style={{ borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
              <div>
                <span style={{ fontSize: '0.88rem', fontWeight: 700, display: 'block' }}>Portion Variants</span>
                <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                  Optional sizing like Half, Full, Large, 2 pcs, etc.
                </span>
              </div>
              <button
                type="button"
                onClick={addVariant}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--primary)',
                  fontWeight: 700,
                  fontSize: '0.82rem',
                  cursor: 'pointer',
                }}
              >
                + Add Portion
              </button>
            </div>

            {formData.variants.map((v, idx) => (
              <div key={idx} style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.5rem', alignItems: 'center' }}>
                <Input
                  placeholder="e.g. Half, Full, 4 pcs"
                  value={v.name}
                  onChange={(e) => updateVariant(idx, 'name', e.target.value)}
                  style={{ flex: 2 }}
                />
                <Input
                  type="number"
                  step="0.01"
                  placeholder="Price (₹)"
                  value={v.price}
                  onChange={(e) => updateVariant(idx, 'price', e.target.value)}
                  style={{ flex: 1 }}
                />
                <button
                  type="button"
                  onClick={() => removeVariant(idx)}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: '#dc2626',
                    cursor: 'pointer',
                    padding: '4px',
                  }}
                  title="Remove variant"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>

          {/* Bestseller Checkbox */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              padding: '0.6rem 0.75rem',
              backgroundColor: 'rgba(234,179,8,0.1)',
              borderRadius: 'var(--radius-sm)',
              border: '1px solid rgba(234,179,8,0.25)',
            }}
          >
            <input
              type="checkbox"
              id="bestseller-check"
              checked={formData.is_bestseller}
              onChange={(e) => setFormData({ ...formData, is_bestseller: e.target.checked })}
              style={{ cursor: 'pointer', width: 16, height: 16 }}
            />
            <label
              htmlFor="bestseller-check"
              style={{ fontSize: '0.85rem', fontWeight: 600, cursor: 'pointer', color: '#713f12' }}
            >
              Mark as Bestseller / Must-Try ⭐
            </label>
          </div>

          {/* Submit / Cancel Footer */}
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1rem' }}>
            <Button variant="outline" type="button" onClick={() => setItemDrawerOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" disabled={savingItem}>
              {savingItem ? 'Saving...' : editingItem ? 'Update Dish' : 'Create Dish'}
            </Button>
          </div>
        </form>
      </Drawer>
    </div>
  );
}
