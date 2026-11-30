import { useEffect, useReducer, useRef, useState } from 'react'
import { Sources, type Source } from '../components/Sources'
import { BusinessResults } from '../components/BusinessResults'
import { LiveLocation } from '../components/LiveLocation'
import { ArrowLeft, Send } from 'lucide-react'
import { LanguageSelect, type Language } from '../components/LanguageSelect'
import { useCallSession } from '../hooks/useCallSession'
import { ChatError, streamChat, type Message } from '../services/chat'

export function TextChat({ language: initialLanguage, savedLocality, keywords }: { language: Language; savedLocality: string; keywords:string[] }) {
  const [language, setLanguage] = useState(initialLanguage)
  const [history, setHistory] = useState<Message[]>([])
  const editor = useRef<HTMLTextAreaElement>(null)
  const [hostDictation, setHostDictation] = useState(false)
  const [dictating, setDictating] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/v1/input-options', {signal:controller.signal})
      .then(async r => {if (r.ok && (await r.json()).wispr_mode === 'host_dictation' && !controller.signal.aborted) setHostDictation(true)})
      .catch(() => {})
    return () => controller.abort()
  }, [])
  const [draft, setDraft] = useState('')
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)
  const [waiting, setWaiting] = useState(false)
  const snapshot = useRef<string | null>(null)
  const [businessRevision, refreshBusinesses] = useReducer((n: number) => n + 1, 0)
  const session = useCallSession(true, initialLanguage)
  const generation = useRef<AbortController>(null)
  const cooldown = useRef<ReturnType<typeof setTimeout>>(undefined)
  const title = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    title.current?.focus()
    return () => {
      generation.current?.abort()
      generation.current = null
      clearTimeout(cooldown.current)
    }
  }, [])

  async function send(text: string) {
    if (!session.id || !text || generation.current || waiting) return
    if (!globalThis.crypto?.randomUUID) {
      setFeedback('Open Vaani over HTTPS or localhost to start a text chat.')
      return
    }
    const controller = new AbortController()
    generation.current = controller
    setQuestion(text)
    setAnswer('')
    setFeedback('')
    setBusy(true)
    const user: Message = { role: 'user', content: text }
    let reply = ''
    let sources: Source[] = []
    try {
      await streamChat({
        result_snapshot_id: snapshot.current, session_id: session.id, request_id: crypto.randomUUID(), generation_id: crypto.randomUUID(),
        language, messages: [user],
      }, controller.signal, delta => {
        if (generation.current !== controller) return
        reply += delta
        setAnswer(reply)
      }, items => { sources = items })
      if (generation.current !== controller) return
      refreshBusinesses()
      setHistory([...history.slice(-18), user, { role: 'assistant', content: reply, sources }])
      setQuestion('')
      setAnswer('')
    } catch (error) {
      if (generation.current !== controller) return
      setFeedback(error instanceof ChatError ? error.message : 'Could not reach text chat. Try again.')
      if (error instanceof ChatError && error.retryAfter > 0) {
        setWaiting(true)
        cooldown.current = setTimeout(() => setWaiting(false), Math.min(error.retryAfter, 86400) * 1000)
      }
    } finally {
      if (generation.current === controller) {
        generation.current = null
        setBusy(false)
      }
    }
  }

  function stop() {
    generation.current?.abort()
    generation.current = null
    setBusy(false)
    setFeedback('Response stopped.')
  }

  return <main id="main-content" className="shell call-page chat-page" tabIndex={-1}>
    <a className="back text-link" href="#home"><ArrowLeft size={17} aria-hidden="true" /> Back to home</a>
    <header className="call-header">
      <h1 ref={title} tabIndex={-1}>Text chat</h1>
      <LanguageSelect label="Chat language" value={language} onChange={setLanguage} />
    </header>
    <section className="panel chat-panel" aria-label="Vaani conversation">
      <p className="muted">Ask Vaani a question. Your recent messages are sent to Groq for a reply. Current weather uses a confirmed map location or approximate GPS when weather lookup is enabled.</p>
      {!history.length && keywords.length > 0 && <fieldset><legend>Your saved topics</legend>
        {keywords.map(topic=><button type="button" className="secondary" key={topic}
          onClick={()=>setDraft(topic)}>{topic}</button>)}</fieldset>}
      {history.length > 0 && <ol className="chat-history" aria-label="Completed messages">
        {history.map((message, index) => <li key={index}><strong>{message.role === 'user' ? 'You' : 'Vaani'}</strong><p>{message.content}</p><Sources items={message.sources} /></li>)}
      </ol>}
      {question && <div className="chat-history">
        <p><strong>You</strong><br />{question}</p>
        {answer && <p><strong>Vaani{feedback ? ' (partial)' : ''}</strong><br />{answer}</p>}
      </div>}
      {session.error && <p role="alert">{session.error} {!session.id && <button onClick={session.retry}>Retry session</button>}</p>}
      <div role="status">{busy ? 'Vaani is responding…' : feedback || (history.length ? 'Response complete.' : '')}</div>
      <div className="actions">
        {busy && <button type="button" className="secondary" onClick={stop}>Stop generation</button>}
        {!busy && question && <button type="button" className="secondary" disabled={waiting} onClick={() => void send(question)}>Retry</button>}
      </div>
      <form className="composer" onSubmit={event => {
        event.preventDefault()
        if (busy || waiting || !draft.trim()) return
        void send(draft.trim())
        setDraft('')
      }}>
        {hostDictation && <button className="secondary" type="button" onClick={()=>{
          setDictating(true); editor.current?.focus()
        }}>Dictate with Wispr Flow</button>}
        {dictating && <p id="wispr-help">Use your installed Flow app’s dictation shortcut or keyboard here. Pause for Flow to insert your words. Correct any names or places, then choose Send. Your next message continues this chat.</p>}
        <label>Your message<textarea ref={editor} rows={dictating ? 4 : 2} aria-describedby={dictating ? 'wispr-help' : undefined}
          value={draft} maxLength={2000} onKeyDown={event=>{
            if (!dictating && event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault(); event.currentTarget.form?.requestSubmit()
            }
          }} onChange={event => setDraft(event.target.value)} /></label>
        <button className="primary" type="submit" disabled={!session.id || busy || waiting || !draft.trim()}><Send size={17} aria-hidden="true" /> Send</button>
      </form>
      <button className="secondary" onClick={async () => {
        if (generation.current) stop()
        if (await session.finish()) window.location.hash = '#home'
      }}>End chat</button>
    </section>
    <p><a href="#transfer">Switch to controlled test receiver</a> · Ends this AI session.</p>
      <BusinessResults pause={()=>{if(generation.current) stop()}} session={session.id} refresh={businessRevision} snapshot={snapshot} />
    {session.id && <LiveLocation onUpdated={refreshBusinesses} session={session.id} savedLocality={savedLocality} refresh={history.length} onChange={() => { if (generation.current) stop() }} />}
  </main>
}
