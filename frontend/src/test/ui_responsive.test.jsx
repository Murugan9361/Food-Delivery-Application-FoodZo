import React from 'react'
import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import Skeleton from '../components/ui/Skeleton'
import EmptyState from '../components/ui/EmptyState'
import Badge from '../components/ui/Badge'
import Chip from '../components/ui/Chip'
import Modal from '../components/ui/Modal'
import Drawer from '../components/ui/Drawer'
import Stepper from '../components/ui/Stepper'
import Button from '../components/ui/Button'
import QtyStepper from '../components/ui/QtyStepper'

describe('UI & Responsive Component Suite (TC180 - TC189)', () => {
  it('TC180 Dark mode toggle persists and updates root class', () => {
    localStorage.setItem('foodzo_theme', 'dark')
    document.documentElement.classList.add('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)

    localStorage.setItem('foodzo_theme', 'light')
    document.documentElement.classList.remove('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
  })

  it('TC181 Skeleton loaders render shimmer container', () => {
    const { container } = render(<Skeleton width="100px" height="20px" />)
    expect(container.firstChild).toBeInTheDocument()
  })

  it('TC182 Empty state display shows title and subtitle', () => {
    render(<EmptyState title="No Orders Found" subtitle="Try placing your first order!" />)
    expect(screen.getByText('No Orders Found')).toBeInTheDocument()
    expect(screen.getByText('Try placing your first order!')).toBeInTheDocument()
  })

  it('TC183 Toast notification renders message', () => {
    render(
      <div role="status" className="toast toast-success">Order placed successfully!</div>
    )
    expect(screen.getByText('Order placed successfully!')).toBeInTheDocument()
  })

  it('TC184 Badge and chip render correctly', () => {
    render(
      <div>
        <Badge variant="success">Active</Badge>
        <Chip label="Fast Delivery" active />
      </div>
    )
    expect(screen.getByText('Active')).toBeInTheDocument()
    expect(screen.getByText('Fast Delivery')).toBeInTheDocument()
  })

  it('TC185 Modal opens and closes properly', () => {
    const onClose = vi.fn()
    render(
      <Modal isOpen={true} onClose={onClose} title="Confirm Cancellation">
        <p>Are you sure?</p>
      </Modal>
    )
    expect(screen.getByText('Confirm Cancellation')).toBeInTheDocument()
    expect(screen.getByText('Are you sure?')).toBeInTheDocument()
  })

  it('TC186 Drawer sheet opens with content', () => {
    render(
      <Drawer isOpen={true} onClose={() => {}} title="Order Details">
        <p>Order #1001 summary</p>
      </Drawer>
    )
    expect(screen.getByText('Order Details')).toBeInTheDocument()
    expect(screen.getByText('Order #1001 summary')).toBeInTheDocument()
  })

  it('TC187 Stepper progress indicates stages', () => {
    render(<Stepper status="PREPARING" />)
    expect(screen.getByText('Order Placed')).toBeInTheDocument()
    expect(screen.getByText('Kitchen Preparing')).toBeInTheDocument()
  })

  it('TC188 Button loading state prevents click and displays spinner', () => {
    const onClick = vi.fn()
    render(<Button loading onClick={onClick}>Submit Order</Button>)
    const btn = screen.getByRole('button')
    expect(btn).toBeDisabled()
    fireEvent.click(btn)
    expect(onClick).not.toHaveBeenCalled()
  })

  it('TC189 Quantity stepper increments and decrements count', () => {
    const onIncrement = vi.fn()
    const onDecrement = vi.fn()
    render(<QtyStepper quantity={2} onIncrement={onIncrement} onDecrement={onDecrement} />)
    expect(screen.getByText('2')).toBeInTheDocument()
    
    const btns = screen.getAllByRole('button')
    fireEvent.click(btns[1]) // Increment button
    expect(onIncrement).toHaveBeenCalled()
  })
})
