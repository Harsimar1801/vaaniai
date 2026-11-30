import { useId } from 'react'

export const languages = [
  ['en-IN', 'English'],
  ['hi-IN', 'हिन्दी'],
  ['hinglish', 'Hinglish'],
  ['ta-IN', 'தமிழ்'],
] as const

export type Language = typeof languages[number][0]

export function LanguageSelect({ label = 'Language', value, onChange }: {
  label?: string
  value: Language
  onChange: (value: Language) => void
}) {
  const id = useId()
  return <div className="language">
    <label htmlFor={id}>{label}</label>
    <select id={id} value={value} onChange={event => onChange(event.target.value as Language)}>
      {languages.map(([id, name]) => <option key={id} value={id} lang={id === 'hinglish' ? 'en-IN' : id}>{name}</option>)}
    </select>
  </div>
}

