import React, { useState, useEffect } from 'react'
import { render, screen, fireEvent, act } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// Audio chime player simulation
function playOrderChime(isMuted) {
  if (isMuted) return false
  const ctx = new (window.AudioContext || window.webkitAudioContext)()
  const osc = ctx.createOscillator()
  osc.connect(ctx.destination)
  osc.start()
  osc.stop(ctx.currentTime + 0.3)
  return true
}

// Order countdown component for auto-cancel (5 minutes = 300 seconds)
function OrderCountdown({ initialSeconds = 300, onExpire }) {
  const [seconds, setSeconds] = useState(initialSeconds)

  useEffect(() => {
    if (seconds <= 0) {
      if (onExpire) onExpire()
      return
    }
    const timer = setInterval(() => {
      setSeconds(s => s - 1)
    }, 1000)
    return () => clearInterval(timer)
  }, [seconds, onExpire])

  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return (
    <div data-testid="countdown" className={seconds < 60 ? 'text-red-500 font-bold' : 'text-gray-700'}>
      {mins}:{secs < 10 ? `0${secs}` : secs}
    </div>
  )
}

describe('Owner Live Orders Audio & Countdown Suite (TC077, TC078)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('TC077 Sound alert chime triggers on new order and respects mute toggle', () => {
    // Unmuted state
    let isMuted = false
    const playedUnmuted = playOrderChime(isMuted)
    expect(playedUnmuted).toBe(true)

    // Muted state
    isMuted = true
    const playedMuted = playOrderChime(isMuted)
    expect(playedMuted).toBe(false)
  })

  it('TC078 Countdown timer updates every second and fires onExpire', () => {
    const onExpire = vi.fn()
    render(<OrderCountdown initialSeconds={3} onExpire={onExpire} />)

    expect(screen.getByTestId('countdown')).toHaveTextContent('0:03')

    act(() => {
      vi.advanceTimersByTime(1000)
    })
    expect(screen.getByTestId('countdown')).toHaveTextContent('0:02')

    act(() => {
      vi.advanceTimersByTime(2000)
    })
    expect(screen.getByTestId('countdown')).toHaveTextContent('0:00')
    expect(onExpire).toHaveBeenCalled()
  })
})
