import { useEffect, useState } from 'react'
import type { Language } from '../components/LanguageSelect'

export function useCallSession(active: boolean, initialLanguage: Language) {
  const [language] = useState(initialLanguage)
  const [id, setId] = useState('')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!active) return
    let closed = false
    let capability = ''
    setId('')
    setError('')
    const end = () => {
      closed = true
      if (capability) {
        void fetch('/api/v1/sessions/' + capability, { method: 'DELETE', keepalive: true }).catch(() => {})
        capability = ''
      }
    }
    async function start() {
      try {
        const response = await fetch('/api/v1/sessions', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ language }),
        })
        if (!response.ok) throw new Error()
        capability = (await response.json()).session_id
        if (!capability) throw new Error()
        if (closed) end()
        else setId(capability)
      } catch {
        if (!closed) setError('Could not start the temporary session. Check your connection.')
      }
    }
    void start()
    const restored = (event: PageTransitionEvent) => {
      if (event.persisted) window.location.replace('#home')
    }
    const offline = () => setError('Connection lost. Reconnect to continue this session before it expires.')
    const online = async () => {
      if (!capability || closed) return
      try {
        const response = await fetch('/api/v1/sessions/' + capability, { cache: 'no-store' })
        if (closed) return
        if (response.status === 404) {
          setError('This session expired. End it and start a fresh session.')
        } else if (response.ok) {
          setError('')
        }
      } catch {
        if (!closed) offline()
      }
    }
    window.addEventListener('offline', offline)
    window.addEventListener('online', online)
    window.addEventListener('pageshow', restored)
    window.addEventListener('pagehide', end)
    return () => {
      window.removeEventListener('offline', offline)
      window.removeEventListener('online', online)
      window.removeEventListener('pageshow', restored)
      window.removeEventListener('pagehide', end)
      end()
    }
  }, [active, language, attempt])

  async function finish() {
    if (!id) return true
    try {
      const response = await fetch('/api/v1/sessions/' + id, { method: 'DELETE' })
      if (!response.ok) throw new Error()
      setId('')
      return true
    } catch {
      setError('Could not confirm deletion. Reconnect and end the session again.')
      return false
    }
  }

  return { id, error, finish, retry: () => setAttempt(value => value + 1) }
}
