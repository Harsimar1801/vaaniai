export type Method = 'dialler'|'copy'|'webrtc'|'pstn'
export interface ConnectionProvider<T> {
  method:Method
  connect(destination:T):Promise<void>
}

export const dialler:ConnectionProvider<string> = {method:'dialler', async connect(phone) {
  if (!/^\+[1-9]\d{6,14}$/.test(phone)) throw Error('Invalid public number.')
  window.location.assign('tel:'+phone)
}}
export const clipboard:ConnectionProvider<string> = {method:'copy', async connect(phone) {
  await navigator.clipboard.writeText(phone)
}}
// A carrier integration must implement this interface before PSTN can be offered.
export interface PSTNProvider extends ConnectionProvider<{confirmedTransferId:string}> { method:'pstn' }

export async function post(path:string, data:unknown) {
  const response = await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(data),cache:'no-store',signal:AbortSignal.timeout(8000)})
  if (!response.ok) throw Error((await response.json()).detail || 'Connection unavailable.')
  return response.json()
}
