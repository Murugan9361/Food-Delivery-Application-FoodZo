import { render, screen } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import OwnerLayout from '../components/layout/OwnerLayout'
import { AuthProvider } from '../context/AuthContext'
import { ThemeProvider } from '../context/ThemeContext'

// Mock api
vi.mock('../api', () => ({
  default: {
    get: vi.fn((url) => {
      if (url === '/owner/restaurant/') {
        return Promise.resolve({
          data: {
            id: 1,
            name: 'Anjappar Chettinad',
            is_approved: true,
            is_open: true,
            is_accepting_orders: true,
            is_currently_open: true,
          },
        })
      }
      return Promise.resolve({ data: {} })
    }),
    patch: vi.fn(() => Promise.resolve({ data: {} })),
  },
}))

describe('Owner Layout & Navigation (Frontend)', () => {
  it('renders all sidebar navigation links', async () => {
    // Set localStorage with owner user
    localStorage.setItem(
      'user',
      JSON.stringify({ username: 'owner1', role: 'RESTAURANT_OWNER' })
    )

    render(
      <MemoryRouter initialEntries={['/owner']}>
        <ThemeProvider>
          <AuthProvider>
            <OwnerLayout />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    )

    // Category section headers matching sidebar design
    expect(screen.getAllByText(/operations/i)[0]).toBeInTheDocument()
    expect(screen.getAllByText(/growth & finance/i)[0]).toBeInTheDocument()
    expect(screen.getAllByText(/configuration/i)[0]).toBeInTheDocument()

    expect(screen.getByText(/overview/i)).toBeInTheDocument()
    expect(screen.getByText(/live orders/i)).toBeInTheDocument()
    expect(screen.getByText(/menu catalog/i)).toBeInTheDocument()
    expect(screen.getByText(/coupons & offers/i)).toBeInTheDocument()
    expect(screen.getByText(/customer reviews/i)).toBeInTheDocument()
    expect(screen.getByText(/analytics/i)).toBeInTheDocument()
    expect(screen.getByText(/settlements/i)).toBeInTheDocument()
    expect(screen.getByText(/store settings/i)).toBeInTheDocument()
  })
})
