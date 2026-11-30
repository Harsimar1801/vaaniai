import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { Home } from './Home'

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it.each([
  [200, 'connected', 'connected'],
  [503, 'unavailable', 'connected'],
  [503, 'connected', 'unavailable'],
])('displays a %s response with PostgreSQL %s and Redis %s', async (code, postgres, redis) => {
  const fetchStatus = vi.fn().mockResolvedValue(new Response(
    JSON.stringify({ backend: 'connected', postgres, redis }), { status: Number(code) }))
  vi.stubGlobal('fetch', fetchStatus)
  render(<Home />)
  expect(screen.getByRole('heading', { name: 'One voice. Endless possibilities.' })).toBeDefined()
  expect(screen.getByRole('link', { name: 'Start a Call' }).getAttribute('href')).toBe('#voice')
  expect(screen.getByText('Allow microphone access to speak. Completed phrases are sent to Groq.')).toBeDefined()
  for (const [label, value] of [['Backend', 'connected'], ['PostgreSQL database', postgres], ['Redis', redis]]) {
    const row = screen.getByText(String(label)).parentElement!
    expect(await within(row).findByText(String(value))).toBeDefined()
  }
  expect(fetchStatus.mock.calls[0][0]).toBe('/api/v1/status')
})

it('marks stores unknown when the API cannot be reached', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
  render(<Home />)
  expect(await screen.findByText('unavailable')).toBeDefined()
  expect(screen.getAllByText('unknown')).toHaveLength(2)
})
