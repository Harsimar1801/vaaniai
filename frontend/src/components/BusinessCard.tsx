import { ArrowUpRight } from 'lucide-react'
import type { Business } from '../types/business'

export function BusinessCard({ business, onConnect, live = false }: { business: Business; live?: boolean; onConnect?: () => void }) {
  const fields = [
    ['Address', business.address], ['Distance', business.distance],
    ['Rating', business.rating == null ? undefined : business.rating + '/5'],
    ['Reviews', business.reviewCount], ['Published price', business.price],
    ['Hours', business.hours], ['Phone', business.phone],
  ].filter(([, value]) => value != null && value !== '')

  return <article className="business-card">
    {business.category && <p className="eyebrow">{business.category}</p>}
    <h3>{business.name}</h3>
    {fields.length > 0 && <dl>{fields.map(([label, value]) => <div key={label}>
      <dt>{label}</dt><dd>{value}</dd>
    </div>)}</dl>}
    {business.sources?.length ? <p className="source-line">Sources · {business.sources.map(source =>
      source.url ? <a key={source.label} href={source.url}>{source.label}</a> :
        <span key={source.label}>{source.label}</span>)}</p> : null}
    {business.retrievedAt && <p className="source-line">{live ? 'Retrieved' : 'Sample retrieval'} · <time dateTime={business.retrievedAt}>
      {new Date(business.retrievedAt).toLocaleString()}</time></p>}
    {business.phone && onConnect && <button type="button" className="secondary" onClick={onConnect}
      aria-label={'Connect to ' + business.name + ' in preview'}>Connect <ArrowUpRight size={16} aria-hidden="true" /></button>}
  </article>
}
