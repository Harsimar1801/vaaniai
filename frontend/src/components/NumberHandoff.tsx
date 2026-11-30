import { useEffect, useRef, useState } from 'react'
import { Copy, Phone } from 'lucide-react'
import { clipboard, dialler, post } from '../services/connections'

type Review = { name: string; phone: string; ticket: string; method: 'dialler' | 'copy' }
export function NumberHandoff({ session, id, snapshot, pause }: { session: string; id: string; snapshot: string; pause: () => void }) {
  const [review, setReview] = useState<Review>()
  const [ready, setReady] = useState(false)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const active = useRef(true)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  const path = '/api/v1/sessions/' + session + '/connections'
  async function run(work: () => Promise<void>) {
    setBusy(true); setMessage('')
    try { await work() } catch (e) { setMessage(e instanceof Error ? e.message : 'Connection failed.'); setReview(undefined) }
    finally { setBusy(false) }
  }
  const choose = (method: Review['method']) => run(async () => {
    const data = await post(path, { business_id: id, snapshot, method })
    if (active.current) { setReview(data); setReady(false) }
  })
  return <fieldset className="handoff-box" disabled={busy}><legend>Connect with this business</legend>
    {!review ? <div className="actions">
      <button type="button" className="primary" onClick={() => choose('dialler')}><Phone size={16} aria-hidden="true" /> Use phone dialler</button>
      <button type="button" className="secondary" onClick={() => choose('copy')}><Copy size={16} aria-hidden="true" /> Copy number</button>
    </div> :
      <>
        <div className="handoff-summary">
          <strong>{review.name}</strong>
          <span>{review.phone} · {review.method === 'copy' ? 'Clipboard copy' : 'Native phone dialler handoff'}</span>
        </div>
        <div className="handoff-notice">
          {review.method === 'copy' ? 'Copy this listed number to your clipboard.' : 'Open your device dialler to place a separate call. Vaani cannot verify whether it connects.'}
        </div>
        <div className="actions">
          {!ready ? <button type="button" className="primary" onClick={() => run(async () => {
            await post(path + '/confirm', { ticket: review.ticket, confirm: true })
            if (active.current) { pause(); setReady(true) }
          })}>Confirm {review.method}</button> :
          <button type="button" className="primary" onClick={() => run(async () => {
            const provider = review.method === 'copy' ? clipboard : dialler
            pause()
            await provider.connect(review.phone)
            setMessage(review.method === 'copy' ? 'Number copied.' : 'Dialler handoff requested. If your device has no handler, use Copy number.')
            setReview(undefined)
          })}>{review.method === 'copy' ? 'Copy confirmed number' : 'Open native dialler'}</button>}
          <button type="button" className="secondary" onClick={() => setReview(undefined)}>Cancel</button>
        </div>
      </>}
    {message && <p role="status">{message}</p>}
  </fieldset>
}
