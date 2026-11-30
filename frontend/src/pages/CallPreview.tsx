import { useEffect, useReducer, useRef, useState } from 'react'
import { ArrowLeft, Captions, FlaskConical, Mic, MicOff, PhoneOff, Search, Send } from 'lucide-react'
import { useCallSession } from '../hooks/useCallSession'
import { VoiceOrb } from '../components/VoiceOrb'
import { LanguageSelect, type Language } from '../components/LanguageSelect'
import { LocationControls } from '../components/LocationControls'
import { BusinessCard } from '../components/BusinessCard'
import { previewBusinesses } from '../services/previewBusinesses'
import { callDuration, callReducer, phaseDelay, phases, startCall, type Phase } from '../store/call'

export function CallPreview({ language, locality }: { language: Language; locality: string }) {
  const [call, dispatch] = useReducer(callReducer, language, value => startCall(value, Date.now()))
  const [now, setNow] = useState(call.startedAt)
  const [draft, setDraft] = useState('')
  const [candidate, setCandidate] = useState('')
  const [transferMessage, setTransferMessage] = useState('')
  const title = useRef<HTMLHeadingElement>(null)
  const confirmation = useRef<HTMLDivElement>(null)
  const connectButton = useRef<HTMLElement | null>(null)
  const disconnected = call.phase === 'disconnected'

  const session = useCallSession(!disconnected, language)

  useEffect(() => { title.current?.focus() }, [])
  useEffect(() => {
    if (candidate) confirmation.current?.focus()
  }, [candidate])
  useEffect(() => {
    if (disconnected) return
    const timer = window.setInterval(() => setNow(Date.now()), 250)
    return () => window.clearInterval(timer)
  }, [disconnected])
  useEffect(() => {
    const phase = call.phase
    if (call.paused || phase === 'listening' || phase === 'disconnected') return
    const timer = window.setTimeout(() => dispatch({ type: 'advance', revision: call.revision }), phaseDelay[phase])
    return () => window.clearTimeout(timer)
  }, [call.phase, call.revision, call.paused])

  function clearTransfer() {
    setCandidate('')
    setTransferMessage('')
  }

  async function end() {
    if (!await session.finish()) return
    setDraft('')
    clearTransfer()
    dispatch({ type: 'end', now: Date.now() })
    title.current?.focus()
  }

  return <>
    <div className="preview-banner">
      <div className="shell preview-banner-inner">
        <div className="preview-notice">
          <FlaskConical size={18} aria-hidden="true" />
          <p><strong>Development preview.</strong> Call states and search results are simulated. The microphone and telephone network are inactive.</p>
        </div>
        <a className="header-cta" href="#home"><ArrowLeft size={15} aria-hidden="true" /> Back to home</a>
      </div>
    </div>
    <main id="main-content" className="shell call-page" tabIndex={-1}>
      <header className="call-topbar">
        <div className="call-topbar-left">
          <div>
            <h1 ref={title} tabIndex={-1}>Call preview</h1>
            <p className="call-sub">Simulated · Not a live call</p>
          </div>
        </div>
        <div className="call-topbar-right">
          {!disconnected && <LanguageSelect label="Call language" value={call.language} onChange={value => {
            clearTransfer()
            dispatch({ type: 'language', value })
          }} />}
        </div>
      </header>
      {!disconnected && session.error && <p role="alert">{session.error} {!session.id && <button className="secondary" onClick={session.retry}>Retry session</button>}</p>}
      <div className="call-layout">
        <section className="panel call-room" aria-label="Call controls">
          <div className="wave-stage">
            <VoiceOrb state={call.phase} />
            <div className="phase-line">
              <span role="status" className="phase">{call.phase}{call.muted ? ' · Mic muted' : ''}</span>
              <span className="timer" role="timer" aria-label="Call duration">{callDuration(call, now)}</span>
            </div>
          </div>
          {disconnected ? <div className="actions">
            <button type="button" className="primary" onClick={() => {
              const time = Date.now()
              setNow(time)
              dispatch({ type: 'start', now: time })
            }}>Start another preview</button>
          </div> : <>
            <div className="call-controls-grid three">
              <button type="button" className="secondary" onClick={() => dispatch({ type: 'mute' })}>
                {call.muted ? <MicOff size={18} aria-hidden="true" /> : <Mic size={18} aria-hidden="true" />}
                {call.muted ? 'Unmute' : 'Mute'}</button>
              <button type="button" className="secondary" aria-pressed={call.captions} onClick={() => dispatch({ type: 'captions' })}>
                <Captions size={18} aria-hidden="true" /> Captions</button>
              <button type="button" className="danger" onClick={end}><PhoneOff size={18} aria-hidden="true" /> End call</button>
            </div>
            {call.captions && <div className="caption" aria-live="polite">
              <div className="caption-header"><strong>Preview captions</strong></div>
              <p>{call.text ? 'You: ' + call.text : 'Type a message to try captions.'}</p>
              {call.results && <p>Vaani: Here are two fictional sample listings.</p>}
            </div>}
            <form className="composer" onSubmit={event => {
              event.preventDefault()
              clearTransfer()
              dispatch({ type: 'submit', text: draft })
              setDraft('')
            }}>
              <label>Type instead<input value={draft} maxLength={300} placeholder="Try “Show me a café nearby”"
                onChange={event => setDraft(event.target.value)} /></label>
              <button type="submit" className="primary" disabled={!draft.trim() || call.phase === 'connecting'}>
                <Send size={16} aria-hidden="true" /> Send</button>
            </form>
          </>}
        </section>
        {!disconnected && <aside className="call-panels" aria-label="Preview options and results">
          <section className="panel call-side">
            <h2>Preview simulator</h2>
            <label>Jump to a state<select value={call.paused ? call.phase : ''} onChange={event => {
              const phase = event.target.value as Phase
              if (phase === 'disconnected') end()
              else {
                clearTransfer()
                dispatch({ type: 'scenario', phase })
              }
            }}><option value="" disabled>Select a state</option>
              {phases.map(phase => <option key={phase} value={phase}>{phase[0].toUpperCase() + phase.slice(1)}</option>)}</select></label>
            {call.paused && <button className="secondary" type="button" onClick={() => dispatch({ type: 'resume' })}>Resume automatic transitions</button>}
          </section>
          <LocationControls initialLocality={locality} onChange={() => {
            clearTransfer()
            dispatch({ type: 'location' })
          }} />
          <section className="panel call-side" aria-labelledby="results-title">
            <h2 id="results-title"><Search size={18} aria-hidden="true" /> Search results</h2>
            {call.results ? <>
              <p>Fictional businesses for layout testing.</p>
              <div className="results">{previewBusinesses.map(business => <BusinessCard key={business.id} business={business}
                onConnect={() => {
                  connectButton.current = document.activeElement as HTMLElement
                  setCandidate(business.name)
                  setTransferMessage('')
                }} />)}</div>
              {candidate && <div ref={confirmation} tabIndex={-1} className="handoff-box">
                <div className="handoff-summary">
                  <strong>Connect to this business?</strong>
                  <span>Simulate connecting to {candidate}?</span>
                </div>
                <div className="handoff-notice">Controlled demonstration · Fictional number. No call will be placed.</div>
                <div className="actions">
                  <button type="button" className="primary" onClick={() => {
                    setCandidate('')
                    setTransferMessage('Connection preview complete. No call was placed.')
                    connectButton.current?.focus()
                  }}>Confirm preview</button>
                  <button type="button" className="secondary" onClick={() => {
                    setCandidate('')
                    connectButton.current?.focus()
                  }}>Cancel</button>
                </div>
              </div>}
              {transferMessage && <p role="status">{transferMessage}</p>}
            </> : <p>{call.phase === 'searching' ? 'Simulating search…' : 'Send a preview message to see sample cards.'}</p>}
          </section>
        </aside>}
      </div>
    </main>
  </>
}
