import React from 'react'
import '@testing-library/jest-dom'
import { vi } from 'vitest'

// Mock Google Maps API
vi.mock('@react-google-maps/api', () => ({
  useJsApiLoader: () => ({ isLoaded: true, loadError: null }),
  GoogleMap: ({ children }) => <div data-testid="google-map-mock">{children}</div>,
  Marker: () => <div data-testid="marker-mock" />,
  MarkerF: () => <div data-testid="marker-mock" />,
  InfoWindow: ({ children }) => <div data-testid="infowindow-mock">{children}</div>,
  Polyline: () => null,
  Autocomplete: ({ children }) => <div data-testid="autocomplete-mock">{children}</div>,
}))

// Mock geolocation
const mockGeolocation = {
  getCurrentPosition: vi.fn((success) =>
    success({
      coords: {
        latitude: 13.0827,
        longitude: 80.2707,
        accuracy: 10,
      },
    })
  ),
  watchPosition: vi.fn(() => 123),
  clearWatch: vi.fn(),
}
Object.defineProperty(global.navigator, 'geolocation', {
  value: mockGeolocation,
  writable: true,
})

// Mock window.matchMedia
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: vi.fn().mockImplementation((query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })),
})

// Mock AudioContext
class MockAudioContext {
  constructor() {}
  createOscillator() {
    return {
      connect: vi.fn(),
      start: vi.fn(),
      stop: vi.fn(),
      frequency: { setValueAtTime: vi.fn() },
    }
  }
  createGain() {
    return {
      connect: vi.fn(),
      gain: {
        setValueAtTime: vi.fn(),
        exponentialRampToValueAtTime: vi.fn(),
      },
    }
  }
  get currentTime() {
    return 0
  }
  get destination() {
    return {}
  }
  close() {
    return Promise.resolve()
  }
}
window.AudioContext = window.AudioContext || MockAudioContext
window.webkitAudioContext = window.webkitAudioContext || MockAudioContext
