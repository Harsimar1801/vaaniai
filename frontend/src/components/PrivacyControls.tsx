import { useState } from 'react'
import { LanguageSelect, type Language } from './LanguageSelect'

export type Profile = { language: Language; locality: string; keywords: string[] }
const topics = ['Books', 'Cafés', 'Public transit', 'Weather', 'Parks', 'Vegetarian', 'Museums', 'Local events']

export function PrivacyControls({ profile, onSave }: {
  profile: Profile | null
  onSave: (profile: Profile | null) => void
}) {
  const [consent, setConsent] = useState(Boolean(profile))
  const [language, setLanguage] = useState<Language>(profile?.language ?? 'en-IN')
  const [locality, setLocality] = useState(profile?.locality ?? '')
  const [keywords, setKeywords] = useState(profile?.keywords ?? [])
  const [message, setMessage] = useState('')

  function clear(message: string) {
    onSave(null)
    setConsent(false)
    setLanguage('en-IN')
    setLocality('')
    setKeywords([])
    setMessage(message)
  }

  return <form className="preferences panel" onSubmit={event => {
    event.preventDefault()
    if (!consent) return
    onSave({ language, locality: locality.trim(), keywords })
    setMessage('Preferences saved for this tab session.')
  }}>
    <h3>Personalization</h3>
    <p>{profile ? 'Preview personalization enabled' : 'Guest mode'}</p>
    <label className="check"><input type="checkbox" checked={consent} onChange={event => {
      if (event.target.checked) setConsent(true)
      else clear('Personalization disabled. Guest mode is active.')
    }} /> Allow preferences for this tab session</label>
    {consent && <>
      <LanguageSelect label="Preferred language" value={language} onChange={setLanguage} />
      <label>Preferred locality<input value={locality} onChange={event => setLocality(event.target.value)}
        maxLength={80} placeholder="City or neighborhood" /></label>
      <fieldset><legend>Preference keywords</legend><div className="topics">
        {topics.map(topic => <label key={topic} className="check"><input type="checkbox"
          checked={keywords.includes(topic)} onChange={event => setKeywords(event.target.checked
            ? [...keywords, topic] : keywords.filter(value => value !== topic))} /> {topic}</label>)}
      </div></fieldset>
      <div className="actions">
        <button className="primary" type="submit">Save preferences</button>
        <button className="secondary" type="button" onClick={() => clear('Personalization disabled. Guest mode is active.')}>Disable personalization</button>
        <button className="danger" type="button" onClick={() => clear('Preview profile deleted.')}>Delete profile</button>
      </div>
    </>}
    {message && <p role="status">{message}</p>}
  </form>
}
