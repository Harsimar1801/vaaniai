import { useEffect, useReducer, useRef, useState } from 'react'
import { ArrowLeft, Captions, Check, Mic, MicOff, Phone, PhoneOff, Search, Send, ShieldCheck } from 'lucide-react'
import { Sources, type Source } from '../components/Sources'
import { BusinessResults } from '../components/BusinessResults'
import { LiveLocation } from '../components/LiveLocation'
import { LanguageSelect, languages, type Language } from '../components/LanguageSelect'
import { VoiceOrb } from '../components/VoiceOrb'
import { useCallSession } from '../hooks/useCallSession'
import { callReducer, startCall, callDuration } from '../store/call'
import type { VoiceOption } from '../audio/tts'
import { VoiceCall } from '../audio/voice'

const phaseTabs = [
  ['listening', 'Listening'],
  ['processing', 'Thinking'],
  ['searching', 'Searching'],
  ['speaking', 'Speaking'],
  ['connecting', 'Connecting'],
] as const

export function LiveCall({ language: initialLanguage, savedLocality }: { language: Language; savedLocality: string }) {
  const [language] = useState(initialLanguage)
  const snapshot = useRef<string | null>(null)
  const [businessRevision, refreshBusinesses] = useReducer((n: number) => n + 1, 0)
  const session = useCallSession(true, language)
  const [call, dispatch] = useReducer(callReducer, language, value => startCall(value, Date.now()))
  const [sources, setSources] = useState<Source[]>([])
  const [caption, setCaption] = useState({ user: '', answer: '' })
  const [showCaptions, setShowCaptions] = useState(true)
  const [notice, setNotice] = useState('')
  const [locationRefresh, setLocationRefresh] = useState(0)
  const [mic, setMic] = useState(false)
  const [auto, setAuto] = useState(true)
  const [voice, setVoice] = useState('')
  const [voices, setVoices] = useState<VoiceOption[]>([])
  const [draft, setDraft] = useState('')
  const [now, setNow] = useState(Date.now)
  const [ended, setEnded] = useState(false)
  const engine = useRef<VoiceCall | null>(null)
  const title = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    title.current?.focus()
    const timer = setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(timer)
  }, [])
  useEffect(() => {
    if (!session.id || ended) return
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
  }, [session.id, language, ended])
  useEffect(() => {
    const refresh = () => setVoices(engine.current?.tts.voices(call.language) ?? [])
    refresh()
    window.speechSynthesis?.addEventListener('voiceschanged', refresh)
    return () => window.speechSynthesis?.removeEventListener('voiceschanged', refresh)
  }, [call.language, session.id])

  async function end() {
    engine.current?.close()
    setMic(false)
    if (await session.finish()) {
      dispatch({ type: 'end', now: Date.now() })
      setEnded(true)
    }
  }

  function restart() {
    const time = Date.now()
    setNow(time)
    setCaption({ user: '', answer: '' })
    setSources([])
    setNotice('')
    setEnded(false)
    dispatch({ type: 'start', now: time })
    session.retry()
  }

  const languageName = languages.find(([code]) => code === call.language)?.[1] ?? 'English'

  if (ended) {
    return <main id="main-content" className="shell end-screen" tabIndex={-1}>
      <section className="panel end-card" aria-labelledby="end-title">
        <div className="end-check"><Check size={24} aria-hidden="true" /></div>
        <h1 id="end-title" ref={title} tabIndex={-1}>Thanks for talking with Vaani.</h1>
        <p>Your call has ended (duration: {callDuration(call, now)}). Temporary conversation data has been deleted from this session.</p>
        <div className="end-status-pill"><ShieldCheck size={15} aria-hidden="true" /> Session status: Ended · Temporary data cleared</div>
        <div className="actions">
          <button type="button" className="primary" onClick={restart}><Phone size={17} aria-hidden="true" /> Start another call</button>
          <a className="secondary" href="#home">Return to home</a>
        </div>
      </section>
    </main>
  }

  return <main id="main-content" className="shell call-page" tabIndex={-1}>
    <header className="call-topbar">
      <div className="call-topbar-left">
        <a className="text-link" href="#home"><ArrowLeft size={16} aria-hidden="true" /> Back</a>
        <div>
          <h1 ref={title} tabIndex={-1}>Talk to Vaani</h1>
          <p className="call-sub">{languageName} · Guest session</p>
        </div>
      </div>
      <div className="call-topbar-right">
        <span className="status-pill">{session.id ? 'Connected' : 'Connecting'}</span>
        <span className="timer" role="timer" aria-label="Call duration">{callDuration(call, now)}</span>
      </div>
    </header>
    <div className="call-layout">
      <section className="panel call-room" aria-label="Voice call">
        <div className="phase-pills" aria-hidden="true">
          {phaseTabs.map(([id, label]) => <span key={id} className={'phase-pill' + (call.phase === id ? ' active' : '')}>{label}</span>)}
        </div>
        <div className="wave-stage">
          <VoiceOrb state={call.phase} />
          <strong className="phase" role="status">{call.phase === 'listening' && !mic ? 'Text available' :
            call.muted && call.phase === 'listening' ? 'Microphone muted' : call.phase === 'processing' ? 'Understanding' : call.phase}</strong>
          <p className="phase-helper">Pause briefly after your question. Vaani sends each completed phrase to Groq and keeps audio in temporary memory.</p>
        </div>
        {(session.error || notice) && <p role="status">{session.error || notice}</p>}
        {showCaptions && (caption.user || caption.answer) && <div className="caption" aria-label="Call captions">
          <div className="caption-header"><span>Live captions</span></div>
          {caption.user && <div className="dialogue-item"><strong>You</strong><p>{caption.user}</p></div>}
          {caption.answer && <div className="dialogue-item ai"><strong>Vaani</strong><p>{caption.answer}</p></div>}
        </div>}
        <Sources items={sources} />
        <div className="call-controls-grid">
          {mic ? <button type="button" className="secondary" aria-pressed={call.muted} onClick={() => {
            engine.current?.mute(!call.muted); dispatch({ type: 'mute' })
          }}>{call.muted ? <MicOff size={17} aria-hidden="true" /> : <Mic size={17} aria-hidden="true" />} {call.muted ? 'Unmute' : 'Mute'}</button>
            : <button type="button" className="secondary" disabled={!session.id || call.phase === 'connecting'} onClick={() => engine.current?.connect()}>
              <Mic size={17} aria-hidden="true" /> Enable microphone</button>}
          <button type="button" className="secondary" aria-pressed={showCaptions} onClick={() => setShowCaptions(v => !v)}>
            <Captions size={17} aria-hidden="true" /> Captions</button>
          {session.error && !session.id && <button type="button" className="secondary" onClick={session.retry}>Retry session</button>}
          <button type="button" className="danger" onClick={() => void end()}><PhoneOff size={17} aria-hidden="true" /> End call</button>
        </div>
        <form className="composer" onSubmit={event => {
          event.preventDefault()
          if (draft.trim() && engine.current) { void engine.current.type(draft.trim()); setDraft('') }
        }}>
          <label>Type instead<input value={draft} maxLength={2000} placeholder="Type your message here..." onChange={e => setDraft(e.target.value)} /></label>
          <button className="primary" disabled={!session.id || !draft.trim()}><Send size={16} aria-hidden="true" /> Send</button>
        </form>
      </section>
      <aside className="call-panels">
        <section className="panel call-side">
          <h2>Speech settings</h2>
          <LanguageSelect label="Call language" value={call.language} onChange={value => {
            engine.current?.configure(value, auto); dispatch({ type: 'language', value }); setVoice('')
            if (engine.current) engine.current.voiceURI = ''
          }} />
          <label className="check"><input type="checkbox" checked={auto} onChange={e => {
            setAuto(e.target.checked); engine.current?.configure(call.language, e.target.checked)
          }} /> Detect spoken language automatically</label>
          <label>Device voice<select value={voice} onChange={e => {
            setVoice(e.target.value); if (engine.current) engine.current.voiceURI = e.target.value
          }}><option value="">{voices.length ? 'Automatic' : 'Captions only'}</option>
            {voices.map(v => <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>)}</select></label>
        </section>
        <BusinessResults pause={() => { engine.current?.close(); setMic(false); setNotice('AI microphone paused. Enable it to resume.') }}
          session={session.id} refresh={businessRevision} snapshot={snapshot} />
        {!businessRevision && <section className="panel call-side" aria-label="Helpful results">
          <h2><Search size={17} aria-hidden="true" /> Helpful results</h2>
          <p>When you ask about nearby shops, services, or timings, matching places and verified source details will appear here.</p>
        </section>}
        <LiveLocation onUpdated={refreshBusinesses} key={session.id} session={session.id} savedLocality={savedLocality} refresh={locationRefresh}
          onChange={() => engine.current?.locationChanged()} />
        <p className="fine"><a className="text-link" href="#transfer">Switch to controlled test receiver</a> · Ends this AI session.</p>
      </aside>
    </div>
  </main>
}
