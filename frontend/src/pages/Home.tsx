import { useEffect, useRef, useState } from 'react'
import { AudioLines, ArrowDown, ArrowRight, Globe2, Keyboard, MapPin, MessageCircle, Phone, ShieldCheck, Sparkles } from 'lucide-react'
import { LanguageSelect, type Language } from '../components/LanguageSelect'
import { SavedPreferences } from '../components/SavedPreferences'
import { profileRequest, type SavedProfile } from '../services/profile'
import { PrivacyControls, type Profile } from '../components/PrivacyControls'
import { ServiceStatus } from '../components/ServiceStatus'
import { VoiceOrb } from '../components/VoiceOrb'
import { useStatus } from '../hooks/useStatus'
import { CallPreview } from './CallPreview'
import { LiveCall } from './LiveCall'
import { Transfer } from './Transfer'
import { TextChat } from './TextChat'

const examples = [
  { Icon: MapPin, title: 'Find a place nearby', example: '“Find a quiet café near me.”', text: 'Explore local options with the details available from their sources.' },
  { Icon: MessageCircle, title: 'Get a quick answer', example: '“Will it rain this afternoon?”', text: 'Ask everyday questions and get an answer you can follow.' },
  { Icon: Globe2, title: 'Use your language', example: '“आज का मौसम कैसा है?”', lang: 'hi', text: 'Choose a call language and switch it as the conversation changes.' },
]

export function Home() {
  const services = useStatus()
  const [hash, setHash] = useState(() => window.location.hash)
  const [language, setLanguage] = useState<Language>('en-IN')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [saved, setSaved] = useState<SavedProfile|null>(null)
  const [topics, setTopics] = useState<string[]>([])
  const [profileError, setProfileError] = useState('')
  const reads = useRef(0)
  const [ready, setReady] = useState(false)
  useEffect(() => {
    let active = true
    const refresh = async () => {
      const seq = ++reads.current
      try {
        const data = await profileRequest()
        if (active && seq === reads.current) { setSaved(old => old?.updated_at === data.profile?.updated_at ? old : data.profile ?? null); setTopics(data.topics ?? []); setProfileError('') }
      } catch {
        if (active && seq === reads.current) { setSaved(null); setProfileError('Saved preferences are unavailable. Guest calls are available.') }
      } finally { if (active) setReady(true) }
    }
    void refresh()
    window.addEventListener('focus', refresh)
    return () => { active = false; window.removeEventListener('focus', refresh) }
  }, [])
  const [manualLanguage, setManualLanguage] = useState(false)
  const liveLanguage = manualLanguage ? language : saved?.language ?? language
  const controls = <SavedPreferences key={hash} saved={saved} topics={topics} onChange={value=>{
    reads.current++; setSaved(value); setManualLanguage(false)
  }} />
  const homeTitle = useRef<HTMLHeadingElement>(null)
  const wasPreview = useRef(false)
  const inCall = hash === '#call'
  const inVoice = hash === '#voice'
  const inChat = hash === '#chat'

  useEffect(() => {
    const navigate = () => setHash(window.location.hash)
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])
  useEffect(() => {
    if (inCall || inVoice || inChat || (wasPreview.current && (!hash || hash === '#home'))) window.scrollTo(0, 0)
    if (!inCall && !inVoice && !inChat && wasPreview.current) {
      if (!hash || hash === '#home') homeTitle.current?.focus()
      else document.getElementById(hash.slice(1))?.scrollIntoView()
    }
    wasPreview.current = inCall || inVoice || inChat
  }, [inCall, inVoice, inChat, hash])

  if (hash === "#transfer" || hash.startsWith("#receiver/")) return <Transfer key={hash} invite={hash.startsWith("#receiver/") ? hash.slice(10) : undefined} />

  return <>
    <a className="skip-link" href="#main-content" onClick={event => {
      event.preventDefault()
      document.getElementById('main-content')?.focus()
    }}>Skip to content</a>
    <header className="site-header">
      <div className="shell header-inner">
        <a className="brand" href="#home"><span className="mark"><AudioLines size={21} aria-hidden="true" /></span> Vaani AI</a>
        <nav aria-label="Main navigation"><a href="#how">How it works</a><a href="#use-cases">Use cases</a><a href="#privacy">Privacy</a></nav>
        <a className="header-cta" href={inCall ? '#home' : '#call'}>{inCall ? 'Exit preview' : 'Try preview'} <ArrowRight size={16} aria-hidden="true" /></a>
      </div>
    </header>
    {(inVoice || inChat) && !ready ? <p role="status">Opening guest session…</p> : inVoice ? <LiveCall language={liveLanguage} savedLocality={saved?.locality ?? ''} /> : inCall ? <CallPreview language={profile?.language ?? language} locality={profile?.locality ?? ''} /> : inChat ? <TextChat keywords={saved?.keywords ?? []} language={liveLanguage} savedLocality={saved?.locality ?? ''} /> : <main id="main-content" tabIndex={-1}>
      <div className="shell" id="home">
        <section className="hero" aria-label="Vaani AI introduction">
          <div className="intro">
            <p className="eyebrow hero-kicker"><Sparkles size={16} aria-hidden="true" /> Voice-first AI assistant</p>
            <h1 ref={homeTitle} tabIndex={-1}>One voice.<br /><span>Endless<br className="hero-break" /> possibilities.</span></h1>
            {saved?.name && <p>Welcome back, {saved.name}.</p>}
            <p className="lead">Ask a question, find a place nearby, or get help with an everyday task. Vaani is designed to make information feel as natural as a conversation.</p>
            <div className="actions hero-actions">
              <a className="primary" href="#voice" aria-describedby="call-note"><Phone size={19} aria-hidden="true" /> Start a Call <ArrowRight size={19} aria-hidden="true" /></a>
              <a className="secondary" href="#chat"><MessageCircle size={19} aria-hidden="true" /> Text chat</a>
              <LanguageSelect value={liveLanguage} onChange={value=>{setManualLanguage(true);setLanguage(value)}} />
            </div>
            <p id="call-note" className="fine">Allow microphone access to speak. Completed phrases are sent to Groq.</p>
          </div>
          <div className="hero-art"><VoiceOrb /></div>
        </section>
        <div className="hero-foot"><span><ShieldCheck size={17} aria-hidden="true" /> Guest access · No account needed</span>
          <a className="text-link" href="#use-cases">Explore use cases <ArrowDown size={17} aria-hidden="true" /></a></div>
        <section id="use-cases" className="content-section">
          <p className="eyebrow">Example use cases</p>
          <h2>What could you ask Vaani?</h2>
          <div className="card-grid">{examples.map(({ Icon, title, example, text, lang }) => <article className="panel feature-card" key={title}>
            <span className="icon-tile"><Icon size={21} aria-hidden="true" /></span>
            <h3>{title}</h3><p className="example" lang={lang}>{example}</p><p>{text}</p>
          </article>)}</div>
        </section>
        <section id="how" className="content-section how">
          <div><p className="eyebrow">How it works</p><h2>Start with a question.</h2>
            <p className="muted">Speak or type a question and follow the reply in captions.</p></div>
          <ol className="how-list">
            <li><Phone aria-hidden="true" /><div><h3>Start a voice call</h3><p>Choose a language and join as a guest.</p></div></li>
            <li><Keyboard aria-hidden="true" /><div><h3>Type what you need</h3><p>Follow the call states with text indicators and optional captions.</p></div></li>
            <li><MapPin aria-hidden="true" /><div><h3>Explore sample results</h3><p>See how addresses, opening hours and sources appear when available.</p></div></li>
          </ol>
        </section>
        <section id="privacy" className="content-section privacy-section">
          <div><p className="eyebrow">Privacy and accessibility</p><h2>Use Vaani your way.</h2>
            <p>Continue as a guest, use your keyboard or turn on captions. Preview call text is cleared when you end or leave the call. You can choose which browser preferences to keep across calls. Live calls request microphone permission and send completed phrases to Groq. End the call to clear its temporary session.</p>
            <div className="phone-note"><Phone size={20} aria-hidden="true" /><div><h3>Telephone access</h3><p>A public telephone number is currently unavailable. Try the browser preview.</p></div></div>
          </div>
          {controls}
          {profileError && <p role="status">{profileError}</p>}
          <details><summary>Development preview preferences</summary><PrivacyControls profile={profile} onSave={setProfile} /></details>
        </section>
        <ServiceStatus services={services} />
      </div>
    </main>}
    {(inVoice || inChat) && ready && <aside className="shell">
      {controls}{profileError && <p role="status">{profileError}</p>}
    </aside>}
    <footer className="shell site-footer"><a className="brand" href="#home"><AudioLines size={19} aria-hidden="true" /> Vaani AI</a><span>Built by VaaniV</span></footer>
  </>
}
