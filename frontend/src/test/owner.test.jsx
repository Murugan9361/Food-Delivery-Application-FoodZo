import { render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import OwnerLayout from '../components/layout/OwnerLayout'
import OwnerMenu from '../pages/owner/OwnerMenu'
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
      if (url === 'owner/categories/') {
        return Promise.resolve({
          data: [
            { id: 1, name: 'Starters' },
            { id: 2, name: 'Main Course' },
          ],
        })
      }
      if (url === 'owner/items/') {
        return Promise.resolve({
          data: [
            {
              id: 101,
              name: 'Paneer Tikka',
              price: '180.00',
              food_type: 'VEG',
              is_veg: true,
              is_available: true,
              is_bestseller: true,
              menu_category: 1,
              category: 'Starters',
              spice_level: 2,
              prep_time_min: 15,
              image_url: 'https://images.unsplash.com/photo-1567188040759-fb8a883dc6d8',
              variants: [{ id: 1, name: '6 pcs', price: '180.00' }],
            },
            {
              id: 102,
              name: 'Chicken Biryani',
              price: '240.00',
              food_type: 'NON_VEG',
              is_veg: false,
              is_available: false,
              is_bestseller: false,
              menu_category: 2,
              category: 'Main Course',
              spice_level: 3,
              prep_time_min: 25,
              variants: [],
            },
          ],
        })
      }
      return Promise.resolve({ data: {} })
    }),
    patch: vi.fn(() => Promise.resolve({ data: {} })),
    post: vi.fn(() => Promise.resolve({ data: {} })),
    delete: vi.fn(() => Promise.resolve({ data: {} })),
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

  it('renders owner menu catalog with categories, dish cards, and stock status', async () => {
    render(
      <MemoryRouter initialEntries={['/owner/menu']}>
        <ThemeProvider>
          <AuthProvider>
            <OwnerMenu />
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Menu Catalog')).toBeInTheDocument()
      expect(screen.getByText('Paneer Tikka')).toBeInTheDocument()
      expect(screen.getByText('Chicken Biryani')).toBeInTheDocument()
      expect(screen.getAllByText('Starters').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('Main Course').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('IN STOCK').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('OUT OF STOCK').length).toBeGreaterThanOrEqual(1)
    })
  })
})
