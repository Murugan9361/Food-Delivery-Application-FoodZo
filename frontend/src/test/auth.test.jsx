import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import Login from '../pages/Login'
import { AuthProvider } from '../context/AuthContext'

describe('Auth Tests (Frontend)', () => {
  it('renders login form with fields and buttons', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <Login />
        </AuthProvider>
      </MemoryRouter>
    )

    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/username/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
  })

  it('allows typing into username and password inputs', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <Login />
        </AuthProvider>
      </MemoryRouter>
    )

    const userInput = screen.getByLabelText(/username/i)
    const passInput = screen.getByLabelText(/password/i)

    fireEvent.change(userInput, { target: { value: 'demo' } })
    fireEvent.change(passInput, { target: { value: 'demo1234' } })

    expect(userInput.value).toBe('demo')
    expect(passInput.value).toBe('demo1234')
  })
})
