import type { Services } from '../types/status'

export async function readStatus(signal: AbortSignal): Promise<Services> {
  const response = await fetch('/api/v1/status', { signal, cache: 'no-store' })
  if (response.status !== 200 && response.status !== 503) throw new Error('Status unavailable')
  const data = await response.json()
  const allowed = ['connected', 'unavailable']
  if (data?.backend !== 'connected' || !allowed.includes(data.postgres) || !allowed.includes(data.redis)) {
    throw new Error('Invalid status')
  }
  return { backend: data.backend, postgres: data.postgres, redis: data.redis }
}
