import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight, AudioLines, CheckCircle2, Eye, Globe2, Keyboard, Lock,
  MapPin, MessageCircle, Mic, Phone, ShieldCheck, Sparkles, Volume2,
} from 'lucide-react'
import { LanguageSelect, languages, type Language } from '../components/LanguageSelect'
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

const steps = [
  { num: '01', Icon: Phone, title: 'Start a call', text: 'Choose your language and begin without creating an account.' },
  { num: '02', Icon: Mic, title: 'Tell us what you need', text: 'Speak naturally, even when mixing languages.' },
  { num: '03', Icon: CheckCircle2, title: 'Get useful answers', text: 'Hear responses, explore relevant results, or connect with a business where supported.' },
]

const accessibilityItems = [
  { Icon: MessageCircle, label: 'Optional live captions' },
  { Icon: Keyboard, label: 'Keyboard navigation' },
  { Icon: Eye, label: 'Screen-reader compatible' },
  { Icon: Sparkles, label: 'Adjustable text size' },
  { Icon: AudioLines, label: 'Text alternatives' },
  { Icon: Volume2, label: 'Visual & spoken statuses' },
]

export function Home() {
  const services = useStatus()
  const [hash, setHash] = useState(() => window.location.hash)
  const [language, setLanguage] = useState<Language>('en-IN')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [saved, setSaved] = useState<SavedProfile | null>(null)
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
  const controls = <SavedPreferences key={hash} saved={saved} topics={topics} onChange={value => {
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

  if (hash === '#transfer' || hash.startsWith('#receiver/')) return <Transfer key={hash} invite={hash.startsWith('#receiver/') ? hash.slice(10) : undefined} />

  const selectLanguage = (value: Language) => { setManualLanguage(true); setLanguage(value) }

  return <>
    <a className="skip-link" href="#main-content" onClick={event => {
      event.preventDefault()
      document.getElementById('main-content')?.focus()
    }}>Skip to content</a>
    <header className="site-header">
      <div className="shell header-inner">
        <a className="brand" href="#home"><span className="mark"><AudioLines size={19} aria-hidden="true" /></span> Vaani AI</a>
        <nav aria-label="Main navigation">
          <a href="#how">How it works</a>
          <a href="#use-cases">What you can ask</a>
          <a href="#privacy">Privacy</a>
        </nav>
        <div className="header-actions">
          <div className="header-lang">
            <LanguageSelect label="Language" value={liveLanguage} onChange={selectLanguage} />
          </div>
          <a className="header-cta" href={inCall ? '#home' : '#call'}>
            {inCall ? 'Exit preview' : 'Try preview'} <ArrowRight size={15} aria-hidden="true" />
          </a>
        </div>
      </div>
    </header>
    {(inVoice || inChat) && !ready ? <p className="shell" role="status">Opening guest session…</p>
      : inVoice ? <LiveCall language={liveLanguage} savedLocality={saved?.locality ?? ''} />
      : inCall ? <CallPreview language={profile?.language ?? language} locality={profile?.locality ?? ''} />
      : inChat ? <TextChat keywords={saved?.keywords ?? []} language={liveLanguage} savedLocality={saved?.locality ?? ''} />
      : <main id="main-content" tabIndex={-1}>
        <div className="shell" id="home">
          <section className="hero" aria-label="Vaani AI introduction">
            <div className="intro">
              <p className="eyebrow hero-kicker">Your everyday voice assistant</p>
              <h1 ref={homeTitle} tabIndex={-1}>One voice.<br /><span>Endless possibilities.</span></h1>
              {saved?.name && <p className="welcome-note">Welcome back, {saved.name}.</p>}
              <p className="lead">Find what you need, ask what’s on your mind, and get things done. Just speak, in the language that feels natural to you.</p>
              <div className="actions hero-actions">
                <a className="primary" href="#voice" aria-describedby="call-note"><Phone size={18} aria-hidden="true" /> Start a Call</a>
                <a className="secondary" href="#chat"><MessageCircle size={18} aria-hidden="true" /> Text chat</a>
              </div>
              <div className="lang-pills" role="group" aria-label="Quick language selection">
                {languages.map(([code, name]) => <button key={code} type="button" className="lang-pill"
                  aria-pressed={liveLanguage === code} lang={code === 'hinglish' ? 'en-IN' : code}
                  onClick={() => selectLanguage(code)}>{name}</button>)}
              </div>
              <p id="call-note" className="fine">Allow microphone access to speak. Completed phrases are sent to Groq.</p>
              <p className="fine">No account needed · Just start speaking.</p>
            </div>
            <aside className="panel hero-preview-card" aria-label="Sample voice session">
              <div className="card-top">
                <div className="card-top-title">
                  <span className="icon-tile"><AudioLines size={17} aria-hidden="true" /></span>
                  <div>
                    <h2>Example conversation</h2>
                    <p>Hinglish · Voice session</p>
                  </div>
                </div>
                <span className="status-pill">Ready</span>
              </div>
              <div className="wave-stage">
                <div className="wave-stage-meta"><span>00:00</span><span>00:12 · Listening</span><span>00:45</span></div>
                <VoiceOrb state="listening" />
              </div>
              <div className="dialogue-list">
                <div className="dialogue-item">
                  <strong>You</strong>
                  <p>“Mere aas paas phone repair shop hai?”</p>
                </div>
                <div className="dialogue-item ai">
                  <strong>Vaani</strong>
                  <p>“Bilkul. Aap abhi kis area mein hain?”</p>
                </div>
              </div>
            </aside>
          </section>
          <div className="hero-foot">
            <span><ShieldCheck size={16} aria-hidden="true" /> No registration</span>
            <span><Globe2 size={16} aria-hidden="true" /> Speak your language</span>
            <span><Sparkles size={16} aria-hidden="true" /> Accessible by design</span>
            <span><Lock size={16} aria-hidden="true" /> Privacy-first sessions</span>
          </div>
          <section id="use-cases" className="content-section">
            <p className="eyebrow">What you can ask</p>
            <h2>A little help with everyday life.</h2>
            <div className="bento-grid">
              <article className="panel feature-card">
                <div>
                  <span className="icon-tile"><MapPin size={19} aria-hidden="true" /></span>
                  <h3>Find nearby services</h3>
                  <p className="example">“Where can I get my phone repaired?”</p>
                  <p>Ask for repair shops, clinics, pharmacies, or local services around your neighbourhood, complete with distance, opening hours, and source details.</p>
                </div>
                <div className="feature-card-foot">
                  <span>Local search · Multiple sources</span>
                  <ArrowRight size={15} aria-hidden="true" />
                </div>
              </article>
              <div className="bento-right">
                <div className="bento-top-pair">
                  <article className="panel feature-card">
                    <div>
                      <span className="icon-tile"><MessageCircle size={19} aria-hidden="true" /></span>
                      <h3>Ask everyday questions</h3>
                      <p className="example">“Will it rain today?”</p>
                      <p>Get quick, clear answers with source attribution when live weather or web data is used.</p>
                    </div>
                  </article>
                  <article className="panel feature-card">
                    <div>
                      <span className="icon-tile"><Globe2 size={19} aria-hidden="true" /></span>
                      <h3>Speak your language</h3>
                      <p className="example" lang="hi">“आज का मौसम कैसा है?”</p>
                      <p>Choose English, हिन्दी, Hinglish, or தமிழ் and switch as the conversation changes.</p>
                    </div>
                  </article>
                </div>
                <article className="panel feature-card">
                  <div>
                    <div className="card-top">
                      <h3>Connect with businesses</h3>
                      <span className="status-pill">Confirmed handoff</span>
                    </div>
                    <p className="example">“Can you connect me to the second shop?”</p>
                    <p>Review the sourced telephone number and confirm before handing off to your phone dialler or copying it.</p>
                  </div>
                </article>
              </div>
            </div>
          </section>
          <section id="how" className="content-section">
            <p className="eyebrow">How it works</p>
            <h2>Just speak. Vaani takes it from there.</h2>
            <ol className="steps-grid">
              {steps.map(({ num, Icon, title, text }) => <li className="step-item" key={num}>
                <div className="step-head"><span className="step-num">{num}</span><Icon size={18} aria-hidden="true" /></div>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>)}
            </ol>
            <div className="ivory-card">
              <div>
                <p className="ivory-greeting">Hello, <span lang="hi">नमस्ते</span>, <span lang="ta">வணக்கம்</span>.</p>
                <h3>Technology that speaks your language.</h3>
                <p>Speak naturally in English, हिन्दी, Hinglish, or தமிழ், and switch languages mid-conversation whenever you feel comfortable.</p>
                <div className="ivory-chips">
                  {languages.map(([code, name]) => <span className="ivory-chip" key={code} lang={code === 'hinglish' ? 'en-IN' : code}>{name}</span>)}
                </div>
              </div>
              <div className="a11y-grid">
                {accessibilityItems.map(({ Icon, label }) => <div className="a11y-item" key={label}>
                  <Icon size={16} aria-hidden="true" /><span>{label}</span>
                </div>)}
              </div>
            </div>
          </section>
          <section id="privacy" className="content-section privacy-band">
            <div>
              <p className="eyebrow">Privacy and accessibility</p>
              <h2>Help is only a phone call away.</h2>
              <p>A public telephone number is currently unavailable for this deployment. Browser-based voice calling and text chat are ready to use right now with no app installation. Guest access is available without an account, and temporary session data clears when your call ends.</p>
            </div>
            <div className="preferences-stack">
              {controls}
              {profileError && <p role="status">{profileError}</p>}
              <details><summary>Development preview preferences</summary><PrivacyControls profile={profile} onSave={setProfile} /></details>
            </div>
          </section>
          <ServiceStatus services={services} />
        </div>
      </main>}
    {(inVoice || inChat) && ready && <aside className="shell call-page">
      <div className="preferences-stack">
        {controls}{profileError && <p role="status">{profileError}</p>}
      </div>
    </aside>}
    <footer className="shell site-footer">
      <a className="brand" href="#home"><AudioLines size={18} aria-hidden="true" /> Vaani AI</a>
      <span>One Voice, Endless Possibilities · Built by VaaniV</span>
    </footer>
  </>
}
