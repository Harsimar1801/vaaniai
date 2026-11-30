import { useEffect, useRef, useState } from 'react'

type Place = { display_name: string; city?: string; locality?: string; attribution?: string }
type LocationState = {
  revision: string
  radius_km: number
  current?: Place & { source: string; accuracy_m?: number }
  pending?: { status: string; query: string; source: string; candidates: Place[] }
}

const lookupMessages: Record<string, string> = {
  review: 'Review this place from your conversation before looking it up.',
  choose: 'Confirm the matching place. Add a city or PIN code if the options are unclear.',
  unknown: 'No match found. Add a city or PIN code and try again.',
  unavailable: 'Place lookup is unavailable. You can still use the name for this call.',
  rate_limited: 'Place lookup is busy. Try again shortly.',
}

export function LiveLocation({ session, savedLocality, refresh, onChange, onUpdated }: {
  session: string
  savedLocality: string
  refresh: number
  onUpdated?: () => void
  onChange: () => void
}) {
  const [state, setState] = useState<LocationState>()
  const [query, setQuery] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const revision = useRef(0)
  const endpoint = '/api/v1/sessions/' + session + '/location'

  async function read() {
    const response = await fetch(endpoint, {cache: 'no-store'})
    if (!response.ok) throw new Error('Could not load the call location.')
    return await response.json() as LocationState
  }

  const refreshRef = useRef(refresh)
  refreshRef.current = refresh
  useEffect(() => {
    if (!session) return
    const version = ++revision.current
    void read().then(value => {
      if (version === revision.current) setState(value)
    }).catch(() => {})
    return () => { revision.current++ }
  }, [session])

  useEffect(() => {
    if (!session || !refresh || busy) return
    const version = revision.current
    const turn = refresh
    void read().then(value => {
      if (version === revision.current && turn === refreshRef.current) setState(value)
    }).catch(() => {})
  }, [refresh, session, busy])

  async function update(fields: Record<string, unknown>) {
    if (!state) return
    const version = ++revision.current
    onChange()
    setBusy(true)
    setNotice(fields.action === 'lookup' ? 'Finding location…' : '')
    try {
      const response = await fetch(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ revision: state.revision, ...fields }),
      })
      if (response.status === 409) {
        const current = await read()
        if (version === revision.current) {
          setState(current)
          setNotice('Location changed during this call. Review it and try again.')
        }
      } else if (!response.ok) {
        throw new Error()
      } else {
        const current = await response.json() as LocationState
        if (version === revision.current) { setState(current); setNotice(''); onUpdated?.() }
      }
    } catch {
      if (version === revision.current) setNotice('Could not update the location. Try again.')
    } finally {
      if (version === revision.current) setBusy(false)
    }
  }

  function locate() {
    if (!navigator.geolocation) {
      setNotice('Browser location is unavailable. Enter a place instead.')
      return
    }
    const version = ++revision.current
    setBusy(true)
    setNotice('Waiting for browser location permission…')
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      if (version !== revision.current) return
      const round = (value: number) => Math.round(value * 100) / 100
      void update({ action: 'gps', coordinates: {
        latitude: round(coords.latitude), longitude: round(coords.longitude),
      }, accuracy_m: coords.accuracy })
    }, () => {
      if (version !== revision.current) return
      setBusy(false)
      setNotice('Browser location could not be accessed. Enter a place instead.')
    }, { enableHighAccuracy: false, timeout: 8000, maximumAge: 0 })
  }

  const pending = state?.pending
  const radius = state?.radius_km ?? 5
  const radii = [...new Set([1, 2, 5, 10, 25, 50, radius])].sort((a, b) => a - b)
  return <section className="panel call-side" aria-labelledby="live-location">
    <div className="card-top">
      <h2 id="live-location">Location</h2>
      <span className="status-pill">{radius} km radius</span>
    </div>
    <p>{state?.current?.display_name ?? 'Choose a location for this call.'}</p>
    {state?.current?.source === 'gps' && <p>Approximate to {Math.ceil((state.current.accuracy_m ?? 0) / 100) / 10} km.</p>}
    <form className="composer" onSubmit={event => {
      event.preventDefault()
      if (query.trim() && !busy) void update({action: 'lookup', query: query.trim()})
    }}>
      <label>Manual location<input value={query} onChange={event => setQuery(event.target.value)}
        maxLength={160} placeholder="Locality, landmark, city or PIN code" /></label>
      <button type="submit" className="secondary" disabled={!state || busy || !query.trim()}>Look up place</button>
    </form>
    <p>Lookup sends public place names or PIN codes to the configured map provider. Browser location shares an approximate position with Vaani. Weather lookups share the approximate point with Open-Meteo. Nearby business searches share the search center and radius with the configured Overpass map service.</p>
    <div className="actions">
      <button type="button" className="secondary" disabled={!state || busy} onClick={locate}>Use my location</button>
      {savedLocality && <button type="button" className="secondary" disabled={!state || busy}
        onClick={() => void update({action: 'lookup', query: savedLocality, source: 'saved'})}>Use saved locality</button>}
    </div>
    {pending && <div className="preferences-stack">
      <p>{pending.query}</p>
      <p role="status">{lookupMessages[pending.status]}</p>
      <div className="actions">
        {pending.candidates.map((candidate, index) => <button className="secondary" type="button"
          key={candidate.display_name} disabled={busy} onClick={() => void update({action: 'confirm', candidate: index})}>
          {candidate.display_name}
        </button>)}
        {pending.status !== 'choose' && <button type="button" className="secondary" disabled={busy}
          onClick={() => void update({action: 'lookup', query: pending.query, source: pending.source})}>Look up this name</button>}
        <button type="button" className="secondary" disabled={busy}
          onClick={() => void update({action: 'confirm'})}>Use name without map match</button>
      </div>
    </div>}
    {(state?.current?.attribution || pending?.candidates.some(place => place.attribution)) &&
      <a className="text-link" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>}
    <label>Search radius<select value={radius} disabled={!state || busy}
      onChange={event => void update({action: 'radius', radius_km: Number(event.target.value)})}>
      {radii.map(value => <option key={value} value={value}>{value} km</option>)}
    </select></label>
    <p>Radius uses straight-line distance.</p>
    {(notice || busy) && <p role="status">{notice || 'Updating location…'}</p>}
  </section>
}
