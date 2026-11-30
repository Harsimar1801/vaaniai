import { useEffect, useState } from 'react'
import { readStatus } from '../services/status'
import type { Services } from '../types/status'

export function useStatus(): Services {
  const [services, setServices] = useState<Services>({
    backend: 'checking', postgres: 'checking', redis: 'checking',
  })
  useEffect(() => {
    let active = true
    let next: ReturnType<typeof setTimeout>
    let controller: AbortController
    async function refresh() {
      controller = new AbortController()
      const timeout = setTimeout(() => controller.abort(), 7000)
      try {
        const observed = await readStatus(controller.signal)
        if (active) setServices(observed)
      } catch {
        if (active) setServices({ backend: 'unavailable', postgres: 'unknown', redis: 'unknown' })
      } finally {
        clearTimeout(timeout)
        if (active) next = setTimeout(refresh, 5000)
      }
    }
    void refresh()
    return () => { active = false; clearTimeout(next); controller.abort() }
  }, [])
  return services
}
