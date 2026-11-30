import { useEffect, useRef, useState } from 'react'
import { languages, type Language } from './LanguageSelect'
import { profileRequest, type Preferences, type SavedProfile, type ProfileCommand } from '../services/profile'

const empty:Preferences = {name:null, language:null, locality:null, keywords:[]}
type Props = {saved:SavedProfile|null; topics:string[]; onChange:(value:SavedProfile|null)=>void}

export function SavedPreferences({saved, topics, onChange}:Props) {
  const [draft, setDraft] = useState<Preferences>(saved ?? empty)
  const [revision, setRevision] = useState(saved?.updated_at ?? null)
  const [consent, setConsent] = useState(false)
  const [erase, setErase] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [open, setOpen] = useState(false)
  const lastField = useRef<'language'|'locality'|null>(null)
  const proposed = useRef<'language'|'locality'|null>(null)
  const title = useRef<HTMLHeadingElement>(null)
  function reset(value:SavedProfile|null) {
    setDraft(value ?? empty); setRevision(value?.updated_at ?? null); setConsent(false); setErase('')
    proposed.current = null
  }
  useEffect(() => { reset(saved) }, [saved])
  useEffect(() => {
    function review(e:Event) {
      const cmd = (e as CustomEvent<ProfileCommand>).detail
      reset(saved); setOpen(true); setMessage('')
      requestAnimationFrame(() => title.current?.focus())
      if (cmd.action === 'language' || cmd.action === 'locality') {
        proposed.current = cmd.action
        setDraft({...saved ?? empty, [cmd.action]:cmd.value})
        setMessage('Review the proposed preference and confirm to save it.')
      } else if (cmd.action === 'delete' || cmd.action === 'disable') {
        if (saved) setErase(cmd.action)
        else setMessage('This browser has no saved profile.')
      } else if (cmd.action === 'remove') {
        if (saved && lastField.current) {
          setDraft({...saved, [lastField.current]:null})
          setMessage('Review removal of your saved ' + lastField.current + '.')
        } else setMessage('Clear the field or uncheck the keyword you want to remove, then confirm.')
      }
    }
    window.addEventListener('vaani-profile-review',review)
    return () => window.removeEventListener('vaani-profile-review',review)
  }, [saved])
  async function submit() {
    if (busy || (!erase && !consent)) return
    setBusy(true)
    try {
      const value = erase ? await profileRequest('DELETE',{confirm:true,revision}) :
        await profileRequest('POST',{name:draft.name, locality:draft.locality, language:draft.language,
          keywords:draft.keywords, consent:true, revision})
      lastField.current = erase ? null : proposed.current
      onChange(value); reset(value); setMessage(erase ? 'Saved profile erased.' : 'Browser preferences saved.')
    } catch (err) { setMessage(err instanceof Error ? err.message : 'Request failed.') }
    finally { setBusy(false) }
  }
  function edit(patch:Partial<Preferences>) { setConsent(false); setDraft({...draft,...patch}) }
  return <section className="panel preferences" aria-label="Browser personalization">
    <div className="preferences-head">
      <div>
        <h3 ref={title} tabIndex={-1}>Browser preferences</h3>
        <p className="muted">{saved ? 'Personalization is enabled on this browser.' : 'Guest access is active.'}</p>
      </div>
      <span className="status-pill">{saved ? 'Saved locally' : 'Guest access active'}</span>
    </div>
    <button type="button" className="secondary" aria-expanded={open} onClick={() => {
      reset(saved); setMessage(''); setOpen(!open)
    }}>{open ? 'Close preferences' : 'Review browser preferences'}</button>
    {open && <form onSubmit={e=>{e.preventDefault(); void submit()}}>
      <fieldset className="preferences-stack" disabled={busy}><legend>Saved across calls on this browser</legend>
      <p className="muted">Anyone using this browser can read or change these preferences. Vaani saves only the fields you approve below, with consent dates. Call history and audio stay out of this profile.</p>
      <label>Preferred name<input value={draft.name ?? ''} maxLength={80} placeholder="Optional greeting name" onChange={e=>edit({name:e.target.value || null})}/></label>
      <label>Saved language<select value={draft.language ?? ''} onChange={e=>edit({language:(e.target.value || null) as Language|null})}>
        <option value="">No preference</option>{languages.map(([code,label])=><option key={code} value={code}>{label}</option>)}
      </select></label>
      <label>Saved locality<input value={draft.locality ?? ''} maxLength={80} placeholder="e.g. Velachery, Chennai" onChange={e=>edit({locality:e.target.value || null})}/></label>
      <fieldset><legend>Approved keywords ({draft.keywords.length}/20)</legend><div className="topics">
        {topics.map(topic=><label className="check" key={topic}><input type="checkbox" checked={draft.keywords.includes(topic)}
          disabled={draft.keywords.length >= 20 && !draft.keywords.includes(topic)} onChange={e=>edit({keywords:e.target.checked ?
            [...draft.keywords,topic] : draft.keywords.filter(k=>k!==topic)})}/>{topic}</label>)}</div></fieldset>
      {erase ? <p>Confirm to erase all saved preferences and return to guest mode.</p> :
        <label className="check"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
          I approve saving these exact preferences for future calls.</label>}
      <div className="actions">
        <button className="primary" disabled={!erase && !consent}>{erase ? 'Confirm erasure' : 'Confirm and save'}</button>
        <button type="button" className="secondary" onClick={()=>{reset(saved);setMessage('Changes discarded.')}}>Cancel changes</button>
        {saved && !erase && <>
          <button type="button" className="secondary" onClick={()=>setErase('disable')}>Disable saved personalization</button>
          <button type="button" className="danger" onClick={()=>setErase('delete')}>Delete saved profile</button>
        </>}
      </div>
      </fieldset>
    </form>}{message && <p role="status">{message}</p>}
  </section>
}
