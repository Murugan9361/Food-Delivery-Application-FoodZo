import React, { createContext, useContext, useState, useCallback, useMemo } from 'react';

const CartContext = createContext(null);
const CART_KEY = 'cart';

function loadCart() {
  try { return JSON.parse(localStorage.getItem(CART_KEY)) || { restaurantId: null, restaurantName: '', items: [] }; }
  catch { return { restaurantId: null, restaurantName: '', items: [] }; }
}

function saveCart(cart) {
  localStorage.setItem(CART_KEY, JSON.stringify(cart));
}

export function CartProvider({ children }) {
  const [cart, setCart] = useState(loadCart);

  const addToCart = useCallback((restaurant, menuItem) => {
    setCart(prev => {
      let next;
      if (prev.restaurantId && prev.restaurantId !== restaurant.id) {
        next = { restaurantId: restaurant.id, restaurantName: restaurant.name, items: [] };
      } else {
        next = { ...prev, restaurantId: restaurant.id, restaurantName: restaurant.name };
      }
      const existing = next.items.find(i => i.id === menuItem.id);
      if (existing) {
        next = { ...next, items: next.items.map(i => i.id === menuItem.id ? { ...i, qty: i.qty + 1 } : i) };
      } else {
        next = { ...next, items: [...next.items, { ...menuItem, qty: 1 }] };
      }
      saveCart(next);
      return next;
    });
  }, []);

  const changeQty = useCallback((itemId, delta) => {
    setCart(prev => {
      const items = prev.items
        .map(i => i.id === itemId ? { ...i, qty: i.qty + delta } : i)
        .filter(i => i.qty > 0);
      const next = { ...prev, items };
      if (items.length === 0) {
        const empty = { restaurantId: null, restaurantName: '', items: [] };
        saveCart(empty);
        return empty;
      }
      saveCart(next);
      return next;
    });
  }, []);

  const clearCart = useCallback(() => {
    const empty = { restaurantId: null, restaurantName: '', items: [] };
    saveCart(empty);
    setCart(empty);
  }, []);

  const total = useMemo(() => cart.items.reduce((s, i) => s + i.price * i.qty, 0), [cart.items]);
  const itemCount = useMemo(() => cart.items.reduce((s, i) => s + i.qty, 0), [cart.items]);

  return (
    <CartContext.Provider value={{ cart, addToCart, changeQty, clearCart, total, itemCount }}>
      {children}
    </CartContext.Provider>
  );
}

export const useCart = () => useContext(CartContext);

