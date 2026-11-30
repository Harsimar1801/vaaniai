import { useState } from 'react'
import type { Services } from '../types/status'

const labels = { backend: 'Backend', postgres: 'PostgreSQL database', redis: 'Redis' } as const

export function ServiceStatus({ services }: { services: Services }) {
  const [report,setReport] = useState<Record<string,string>>({})
  async function check() {
    try {
      const r = await fetch('/api/v1/readiness',{cache:'no-store'})
      if (!r.ok) throw Error()
      const data = await r.json()
      data.browser_tts = window.speechSynthesis?.getVoices().some(v=>v.localService) ? 'available' : 'no local voices reported'
      setReport(data)
    } catch {setReport({readiness:'failed'})}
  }
  return <section className="status-panel" aria-labelledby="status-title">
    <h2 id="status-title">Service status</h2>
    <dl aria-live="polite" className="status-list">
      {(Object.keys(labels) as (keyof Services)[]).map(key =>
        <div className="service" key={key}><dt>{labels[key]}</dt>
          <dd data-state={services[key]}><i aria-hidden="true" />{services[key]}</dd>
        </div>)}
    </dl>
    <button className="secondary" onClick={()=>void check()}>Check provider readiness</button>
    {Object.keys(report).length>0 && <><p>Configured services still need a live test. Store availability is checked now.</p>
      <dl>{Object.entries(report).map(([name,value])=><div key={name}><dt>{name.replaceAll('_',' ')}</dt><dd>{value}</dd></div>)}</dl></>}
  </section>
}
