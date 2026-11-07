import React, { useState, useEffect } from 'react';
import { X, Plus, Minus, Check, Flame } from 'lucide-react';
import Drawer from './ui/Drawer';
import Button from './ui/Button';

export default function DishCustomizationSheet({
  isOpen,
  onClose,
  dish,
  onAddToCart,
}) {
  if (!dish) return null;

  const [selectedVariant, setSelectedVariant] = useState(null);
  const [selectedAddons, setSelectedAddons] = useState([]);
  const [specialInstructions, setSpecialInstructions] = useState('');

  // Reset or initialize when dish changes
  useEffect(() => {
    if (dish?.variants && dish.variants.length > 0) {
      setSelectedVariant(dish.variants[0]);
    } else {
      setSelectedVariant(null);
    }
    setSelectedAddons([]);
    setSpecialInstructions('');
  }, [dish]);

  const handleToggleAddon = (addon, group) => {
    const isSelected = selectedAddons.some((a) => a.id === addon.id);
    if (isSelected) {
      setSelectedAddons(selectedAddons.filter((a) => a.id !== addon.id));
    } else {
      // Check max select limit of group
      const currentInGroup = selectedAddons.filter((a) =>
        group.addons.some((ga) => ga.id === a.id)
      ).length;

      if (group.max_select && currentInGroup >= group.max_select) {
        // If single select radio behavior, replace
        if (group.max_select === 1) {
          const filtered = selectedAddons.filter(
            (a) => !group.addons.some((ga) => ga.id === a.id)
          );
          setSelectedAddons([...filtered, addon]);
          return;
        }
        return;
      }
      setSelectedAddons([...selectedAddons, addon]);
    }
  };

  // Compute live price
  const basePrice = selectedVariant
    ? Number(selectedVariant.price)
    : Number(dish.price || 0);

  const addonsTotal = selectedAddons.reduce(
    (sum, a) => sum + Number(a.price || 0),
    0
  );

  const finalUnitPrice = basePrice + addonsTotal;

  const handleConfirm = () => {
    onAddToCart({
      ...dish,
      unit_price: finalUnitPrice,
      variant_name: selectedVariant ? selectedVariant.name : '',
      addons: selectedAddons.map((a) => ({ id: a.id, name: a.name, price: Number(a.price) })),
      special_instructions: specialInstructions,
    });
    onClose();
  };

  return (
    <Drawer isOpen={isOpen} onClose={onClose} title="Customize Dish">
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem', paddingBottom: '5rem' }}>
        {/* Dish Summary Header */}
        <div style={{ display: 'flex', gap: '1rem', borderBottom: '1px solid var(--border)', paddingBottom: '1rem' }}>
          {dish.image_url && (
            <img
              src={dish.image_url}
              alt={dish.name}
              style={{ width: 72, height: 72, borderRadius: 'var(--radius-md)', objectFit: 'cover' }}
            />
          )}
          <div style={{ flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: 2 }}>
              <span
                style={{
                  width: 13,
                  height: 13,
                  border: `2px solid ${dish.food_type === 'VEG' ? '#1BA672' : '#E5484D'}`,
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
                    backgroundColor: dish.food_type === 'VEG' ? '#1BA672' : '#E5484D',
                  }}
                />
              </span>
              <span style={{ fontWeight: 800, fontSize: '1.05rem' }}>{dish.name}</span>
            </div>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted)', lineHeight: 1.4 }}>
              {dish.description}
            </div>
          </div>
        </div>

        {/* Portion Variants */}
        {dish.variants && dish.variants.length > 0 && (
          <div>
            <div style={{ fontSize: '0.92rem', fontWeight: 700, marginBottom: '0.6rem' }}>
              Choose Portion Size <span style={{ color: 'var(--danger)', fontSize: '0.8rem' }}>*</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
              {dish.variants.map((v) => {
                const isSelected = selectedVariant?.id === v.id;
                return (
                  <label
                    key={v.id}
                    onClick={() => setSelectedVariant(v)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.75rem 1rem',
                      borderRadius: 'var(--radius-md)',
                      border: isSelected ? '2px solid var(--primary)' : '1px solid var(--border)',
                      backgroundColor: isSelected ? 'rgba(255,107,53,0.06)' : 'var(--surface)',
                      cursor: 'pointer',
                      transition: 'all 0.15s ease',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                      <input
                        type="radio"
                        name="dish-variant"
                        checked={isSelected}
                        onChange={() => setSelectedVariant(v)}
                      />
                      <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>{v.name}</span>
                    </div>
                    <span style={{ fontWeight: 700 }}>₹{v.price}</span>
                  </label>
                );
              })}
            </div>
          </div>
        )}

        {/* Addon Groups */}
        {dish.addon_groups?.map((group) => (
          <div key={group.id}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
              <div style={{ fontSize: '0.92rem', fontWeight: 700 }}>{group.name}</div>
              <span style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                {group.max_select === 1 ? 'Choose up to 1' : `Choose up to ${group.max_select}`}
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
              {group.addons.map((ad) => {
                const isChecked = selectedAddons.some((a) => a.id === ad.id);
                return (
                  <label
                    key={ad.id}
                    onClick={() => handleToggleAddon(ad, group)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.7rem 1rem',
                      borderRadius: 'var(--radius-md)',
                      border: isChecked ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                      backgroundColor: isChecked ? 'rgba(255,107,53,0.04)' : 'var(--surface)',
                      cursor: 'pointer',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={() => {}}
                      />
                      <span style={{ fontSize: '0.88rem' }}>{ad.name}</span>
                    </div>
                    <span style={{ fontWeight: 600, fontSize: '0.85rem' }}>+₹{ad.price}</span>
                  </label>
                );
              })}
            </div>
          </div>
        ))}

        {/* Special Instructions Note */}
        <div>
          <label style={{ fontSize: '0.88rem', fontWeight: 700, display: 'block', marginBottom: '0.4rem' }}>
            Special Cooking Instructions
          </label>
          <input
            type="text"
            placeholder="e.g. Less spicy, extra onions, no cutlery..."
            value={specialInstructions}
            onChange={(e) => setSpecialInstructions(e.target.value)}
            style={{
              width: '100%',
              padding: '0.65rem 0.85rem',
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border)',
              backgroundColor: 'var(--bg)',
              color: 'var(--ink)',
              fontSize: '0.85rem',
            }}
          />
        </div>
      </div>

      {/* Floating Bottom Add Bar */}
      <div
        style={{
          position: 'sticky',
          bottom: 0,
          left: 0,
          right: 0,
          padding: '1rem',
          backgroundColor: 'var(--surface)',
          borderTop: '1px solid var(--border)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          boxShadow: 'var(--shadow-lg)',
        }}
      >
        <div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Total Item Price</div>
          <div style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--primary)' }}>
            ₹{finalUnitPrice}
          </div>
        </div>

        <Button variant="primary" onClick={handleConfirm} style={{ padding: '0.7rem 1.75rem' }}>
          Add Item to Cart
        </Button>
      </div>
    </Drawer>
  );
}
