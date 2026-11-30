import type { Language } from '../components/LanguageSelect'

export type Preferences = {name:string|null; language:Language|null; locality:string|null; keywords:string[]}
export type SavedProfile = Preferences & {updated_at:string; consented_at:string}
export type ProfileCommand = {action:'view'|'language'|'locality'|'remove'|'delete'|'disable'; value?:string}
export function reviewProfile(command: ProfileCommand) {
  window.dispatchEvent(new CustomEvent('vaani-profile-review',{detail:command}))
}

export async function profileRequest(method='GET', body?:unknown, readback=false) {
  const response = await fetch('/api/v1/profile' + (readback ? '?readback=true' : ''), {method, cache:'no-store', credentials:'same-origin',
    signal:AbortSignal.timeout(6000), headers:{'X-Vaani-Profile':'1','Content-Type':'application/json'},
    body:body === undefined ? undefined : JSON.stringify(body)})
  if (!response.ok) throw new Error(response.status === 409 ? 'Preferences changed. Reload and review them again.' :
    'Could not access saved preferences. You can continue as a guest.')
  return response.status === 204 ? null : response.json()
}
