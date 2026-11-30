import { ArrowUpRight, Star } from 'lucide-react'
import type { Business } from '../types/business'

export function BusinessCard({ business, onConnect, live = false }: { business: Business; live?: boolean; onConnect?: () => void }) {
  const fields = [
    ['Address', business.address], ['Distance', business.distance],
    ['Rating', business.rating == null ? undefined : business.rating + '/5'],
    ['Reviews', business.reviewCount], ['Published price', business.price],
    ['Hours', business.hours], ['Phone', business.phone],
  ].filter(([, value]) => value != null && value !== '')

  return <article className="business-card">
    <div className="business-card-head">
      <div>
        {business.category && <p className="eyebrow">{business.category}</p>}
        <h3>{business.name}</h3>
      </div>
      {business.rating != null && <span className="status-pill"><Star size={12} aria-hidden="true" /> {business.rating}</span>}
    </div>
    {fields.length > 0 && <dl>{fields.map(([label, value]) => <div key={label}>
      <dt>{label}</dt><dd>{value}</dd>
    </div>)}</dl>}
    {business.sources?.length ? <p className="source-line">Sources · {business.sources.map((source, i) => <span key={source.label}>
      {i > 0 && ' · '}
      {source.url ? <a href={source.url}>{source.label}</a> : <span>{source.label}</span>}
    </span>)}</p> : null}
    {business.retrievedAt && <p className="source-line">{live ? 'Retrieved' : 'Sample retrieval'} · <time dateTime={business.retrievedAt}>
      {new Date(business.retrievedAt).toLocaleString()}</time></p>}
    {business.phone && onConnect && <button type="button" className="primary" onClick={onConnect}
      aria-label={'Connect to ' + business.name + ' in preview'}>Connect <ArrowUpRight size={16} aria-hidden="true" /></button>}
  </article>
}
