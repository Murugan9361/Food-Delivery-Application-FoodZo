import { render, screen, act } from '@testing-library/react'
import { describe, it, expect, beforeEach } from 'vitest'
import { CartProvider, useCart } from '../context/CartContext'

function TestCartConsumer() {
  const { cart, addToCart, changeQty, clearCart, total, itemCount } = useCart()
  return (
    <div>
      <span data-testid="cart-count">{itemCount}</span>
      <span data-testid="cart-total">{total}</span>
      <button
        onClick={() =>
          addToCart(
            { id: 10, name: 'Anjappar' },
            { id: 101, name: 'Biryani', price: 250 }
          )
        }
      >
        Add Biryani
      </button>
      <button onClick={() => changeQty(101, -1)}>Decrement</button>
      <button onClick={() => clearCart()}>Clear</button>
    </div>
  )
}

describe('Cart Tests (Frontend)', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('adds items, calculates total and updates itemCount', () => {
    render(
      <CartProvider>
        <TestCartConsumer />
      </CartProvider>
    )

    expect(screen.getByTestId('cart-count')).toHaveTextContent('0')
    expect(screen.getByTestId('cart-total')).toHaveTextContent('0')

    const addBtn = screen.getByText('Add Biryani')
    act(() => {
      addBtn.click()
    })

    expect(screen.getByTestId('cart-count')).toHaveTextContent('1')
    expect(screen.getByTestId('cart-total')).toHaveTextContent('250')

    act(() => {
      addBtn.click()
    })

    expect(screen.getByTestId('cart-count')).toHaveTextContent('2')
    expect(screen.getByTestId('cart-total')).toHaveTextContent('500')
  })

  it('clears cart successfully', () => {
    render(
      <CartProvider>
        <TestCartConsumer />
      </CartProvider>
    )

    const addBtn = screen.getByText('Add Biryani')
    const clearBtn = screen.getByText('Clear')

    act(() => {
      addBtn.click()
    })
    expect(screen.getByTestId('cart-count')).toHaveTextContent('1')

    act(() => {
      clearBtn.click()
    })
    expect(screen.getByTestId('cart-count')).toHaveTextContent('0')
    expect(screen.getByTestId('cart-total')).toHaveTextContent('0')
  })
})
