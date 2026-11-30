import { useEffect, useReducer, useRef, useState } from 'react'
import { Mic, MicOff, PhoneOff, Send } from 'lucide-react'
import { Sources, type Source } from '../components/Sources'
import { BusinessResults } from '../components/BusinessResults'
import { LiveLocation } from '../components/LiveLocation'
import { LanguageSelect, type Language } from '../components/LanguageSelect'
import { VoiceOrb } from '../components/VoiceOrb'
import { useCallSession } from '../hooks/useCallSession'
import { callReducer, startCall, callDuration } from '../store/call'
import type { VoiceOption } from '../audio/tts'
import { VoiceCall } from '../audio/voice'

export function LiveCall({ language: initialLanguage, savedLocality }: { language: Language; savedLocality: string }) {
  const [language] = useState(initialLanguage)
  const snapshot = useRef<string | null>(null)
  const [businessRevision, refreshBusinesses] = useReducer((n: number) => n + 1, 0)
  const session = useCallSession(true, language)
  const [call, dispatch] = useReducer(callReducer, language, value => startCall(value, Date.now()))
  const [sources, setSources] = useState<Source[]>([])
  const [caption, setCaption] = useState({ user: '', answer: '' })
  const [notice, setNotice] = useState('')
  const [locationRefresh, setLocationRefresh] = useState(0)
  const [mic, setMic] = useState(false)
  const [auto, setAuto] = useState(true)
  const [voice, setVoice] = useState('')
  const [voices, setVoices] = useState<VoiceOption[]>([])
  const [draft, setDraft] = useState('')
  const [now, setNow] = useState(Date.now)
  const engine = useRef<VoiceCall | null>(null)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    title.current?.focus()
    const timer = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(timer)
  }, [])
  useEffect(() => {
    if (!session.id) return
    const current = new VoiceCall(session.id, language, {
      phase: value => dispatch({ type: 'live', phase: value }),
      caption: (user, answer) => setCaption({ user, answer }), notice: setNotice, mic: setMic,
      sources: setSources,
      resultSnapshot: () => snapshot.current,
      refreshLocation: () => { setLocationRefresh(value => value + 1); refreshBusinesses() },
    })
    engine.current = current
    current.connect()
    const cleanup = () => current.close()
    window.addEventListener('pagehide', cleanup)
    return () => { cleanup(); engine.current = null; window.removeEventListener('pagehide', cleanup) }
  }, [session.id, language])
  useEffect(() => {
    const refresh = () => setVoices(engine.current?.tts.voices(call.language) ?? [])
    refresh()
    window.speechSynthesis?.addEventListener('voiceschanged', refresh)
    return () => window.speechSynthesis?.removeEventListener('voiceschanged', refresh)
  }, [call.language, session.id])

  async function end() {
    engine.current?.close()
    setMic(false)
    if (await session.finish()) window.location.hash = '#home'
  }
  return <main id="main-content" className="shell call-page" tabIndex={-1}>
    <header className="call-header"><h1 ref={title} tabIndex={-1}>Talk to Vaani</h1>
      <span role="timer" aria-label="Call duration">{callDuration(call, now)}</span></header>
    <div className="call-layout"><section className="panel call-room" aria-label="Voice call">
      <VoiceOrb state={call.phase} />
      <strong className="phase" role="status">{call.phase === 'listening' && !mic ? 'Text available' :
        call.muted && call.phase === 'listening' ? 'Microphone muted' : call.phase}</strong>
      <p role="status">{session.error || notice}</p>
      <div className="actions">
        {mic ? <button className="secondary" aria-pressed={call.muted} onClick={() => {
          engine.current?.mute(!call.muted); dispatch({ type: 'mute' })
        }}>{call.muted ? <Mic /> : <MicOff />} {call.muted ? 'Unmute' : 'Mute'}</button>
          : <button className="secondary" disabled={!session.id || call.phase === 'connecting'} onClick={() => engine.current?.connect()}>Enable microphone</button>}
        {session.error && !session.id && <button className="secondary" onClick={session.retry}>Retry session</button>}
        <button className="danger" onClick={() => void end()}><PhoneOff /> End call</button>
      </div>
      {(caption.user || caption.answer) && <div className="caption" aria-label="Call captions">
        {caption.user && <p><strong>You</strong> {caption.user}</p>}
        {caption.answer && <p><strong>Vaani</strong> {caption.answer}</p>}
      </div>}
      <Sources items={sources} />
      <form className="composer" onSubmit={event => {
        event.preventDefault()
        if (draft.trim() && engine.current) { void engine.current.type(draft.trim()); setDraft('') }
      }}><label>Type instead<input value={draft} maxLength={2000} onChange={e => setDraft(e.target.value)} /></label>
        <button className="primary" disabled={!session.id || !draft.trim()}><Send /> Send</button></form>
    </section><aside className="call-panels"><section className="panel call-side"><h2>Speech settings</h2>
      <LanguageSelect label="Call language" value={call.language} onChange={value => {
        engine.current?.configure(value, auto); dispatch({ type: 'language', value }); setVoice('')
        if (engine.current) engine.current.voiceURI = ''
      }} />
      <label><input type="checkbox" checked={auto} onChange={e => {
        setAuto(e.target.checked); engine.current?.configure(call.language, e.target.checked)
      }} /> Detect spoken language automatically</label>
      <label>Device voice<select value={voice} onChange={e => {
        setVoice(e.target.value); if (engine.current) engine.current.voiceURI = e.target.value
      }}><option value="">{voices.length ? 'Automatic' : 'Captions only'}</option>
        {voices.map(v => <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>)}</select></label>
      <p>Pause briefly after your question. Vaani sends each completed phrase to Groq and keeps audio in temporary memory.</p>
    </section>
      <p><a href="#transfer">Switch to controlled test receiver</a> · Ends this AI session.</p>
      <BusinessResults pause={()=>{engine.current?.close();setMic(false);setNotice("AI microphone paused. Enable it to resume.")}} session={session.id} refresh={businessRevision} snapshot={snapshot} />
      <LiveLocation onUpdated={refreshBusinesses} key={session.id} session={session.id} savedLocality={savedLocality} refresh={locationRefresh}
        onChange={() => engine.current?.locationChanged()} />
    </aside></div>
  </main>
}
