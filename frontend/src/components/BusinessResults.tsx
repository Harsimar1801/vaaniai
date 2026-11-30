import { useEffect, useState } from 'react'
import { NumberHandoff } from './NumberHandoff'
import { BusinessCard } from './BusinessCard'

type Listing = {
  business_id: string; name: string; category: string; address?: string; phone?: string; website?: string
  opening_hours?: string; availability?: string; price_inr?: number; distance_km?: number
  rating?: number; review_count?: number; sources: string[]; retrieved_at: string
  ranking_reasons: string[]; conflicts: string[]
}
type Results = { snapshot: string; status: string; results: Listing[]; total: number }

export function BusinessResults({ session, refresh, snapshot, pause }: {
  pause:()=>void; session: string; refresh: number; snapshot: {current: string | null}
}) {
  const [data, setData] = useState<Results>()
  useEffect(() => {
    const controller = new AbortController()
    snapshot.current = null
    setData(undefined)
    if (session) void fetch('/api/v1/sessions/' + session + '/businesses', {signal:controller.signal, cache:'no-store'})
      .then(async response => {
        if (!response.ok) return
        const value: Results = await response.json()
        if (!controller.signal.aborted && value.status && Array.isArray(value.results)) {
          setData(value)
          snapshot.current = value.snapshot
        }
      }).catch(() => {})
    return () => { controller.abort(); snapshot.current = null }
  }, [session, refresh, snapshot])
  if (!data) return null
  return <section className="panel call-side" aria-label="Nearby businesses">
    <div className="card-top">
      <h2>Nearby businesses</h2>
      {data.results.length > 0 && <span className="status-pill">{data.results.length} found</span>}
    </div>
    <p>{data.status}</p>
    <div className="results">
      {data.results.map((r, index) => <div className="results" key={r.business_id}><BusinessCard live business={{
        id:r.business_id, name:r.name, category:r.category?.replaceAll('_',' '), address:r.address,
        phone:r.phone, hours:r.opening_hours, rating:r.rating, reviewCount:r.review_count,
        distance:r.distance_km == null ? undefined : r.distance_km.toFixed(2) + ' km straight-line',
        price:r.price_inr == null ? 'Unknown' : '₹' + r.price_inr, retrievedAt:r.retrieved_at,
        sources:r.sources.map((url,i) => ({url,label:(new URL(url).hostname === 'www.openstreetmap.org' ? 'OpenStreetMap record' : new URL(url).hostname) + ' ' + (i+1)})),
      }} />
      {r.phone && /^\+[1-9]\d{6,14}$/.test(r.phone) && <NumberHandoff key={data.snapshot} session={session} snapshot={data.snapshot} id={r.business_id} pause={pause}/>}
      <p>Option {index+1} · Availability {r.availability ?? 'unknown'}</p>
      {r.website && <a className="text-link" href={r.website} rel="noreferrer" target="_blank">Business website</a>}
      {r.conflicts.length > 0 && <p>Sources disagree on {r.conflicts.join(', ')}.</p>}
      <details><summary>Why this result?</summary>{r.ranking_reasons.join('. ')}</details></div>)}
    </div>
    {data.total > data.results.length && <p>Ask for more options to see additional matches.</p>}
    {data.results.length > 0 && <a className="text-link" href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors · ODbL</a>}
  </section>
}
