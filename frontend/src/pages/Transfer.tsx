import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, Phone } from 'lucide-react'
import { post } from '../services/connections'
import { VoicePeer, type Access } from '../services/peer'

export function Transfer({ invite }: { invite?: string }) {
  const [state, status] = useState('ready')
  const [link, setLink] = useState('')
  const audio = useRef<HTMLAudioElement>(null)
  const peer = useRef<VoicePeer | null>(null)
  const active = useRef(true)
  const cancelled = useRef(false)
  useEffect(() => {
    active.current = true
    const end = () => { active.current = false; peer.current?.close() }
    window.addEventListener('pagehide', end)
    return () => { end(); window.removeEventListener('pagehide', end) }
  }, [])
  async function start() {
    status('connecting')
    try {
      let access: Access
      if (invite) {
        const [room, key] = invite.split('/')
        access = { room, key, role: 'receiver' }
      } else {
        const keys = await post('/api/v1/transfers', { confirm: true })
        if (!active.current || cancelled.current) return
        access = { room: keys.room, key: keys.caller, role: 'caller' }
        setLink(location.origin + location.pathname + '#receiver/' + keys.room + '/' + keys.receiver)
      }
      const current = new VoicePeer(audio.current!, status)
      peer.current = current
      await current.connect(access)
    } catch (error) {
      peer.current?.close('failed')
      status(error instanceof Error && error.message.includes('busy') ? 'busy' : 'failed')
    }
  }
  return <main className="shell end-screen" id="main-content" tabIndex={-1}>
    <section className="panel end-card">
      <span className="status-pill warn">Controlled demonstration</span>
      <h1>{invite ? 'Private test receiver' : 'Controlled WebRTC transfer'}</h1>
      <p>Speak directly with the invited browser. Only microphone audio is shared. This demo uses no telephone network or recording.</p>
      <strong className="end-status-pill" role="status">{state}</strong>
      {state === 'ready' && <button className="primary" onClick={start}>
        <Phone size={16} aria-hidden="true" /> {invite ? 'Join private receiver' : 'Confirm controlled receiver'}
      </button>}
      {link && ['connecting', 'waiting'].includes(state) && <div className="preferences-stack" style={{ width: '100%', textAlign: 'left' }}>
        <label>Private receiver link<input readOnly value={link} onFocus={e => e.target.select()} /></label>
        <p className="fine">Open in a second browser session on this machine or share privately with your test partner.</p>
      </div>}
      {state === 'incoming' && <div className="actions">
        <button className="primary" onClick={() => void peer.current?.accept()}>Accept audio connection</button>
        <button className="secondary" onClick={() => peer.current?.reject()}>Reject</button>
      </div>}
      <audio ref={audio} autoPlay controls aria-label="Remote microphone audio" style={{ width: '100%' }} />
      {['connecting', 'waiting', 'incoming', 'accepting', 'accepted', 'connected'].includes(state) &&
        <button className="danger" onClick={() => { cancelled.current = true; peer.current?.close(); status('disconnected') }}>Disconnect</button>}
      <a className="text-link" href="#home"><ArrowLeft size={16} aria-hidden="true" /> Return to Vaani</a>
    </section>
  </main>
}
