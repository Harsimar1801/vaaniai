import { useEffect, useRef, useState } from 'react'
import { clipboard, dialler, post } from '../services/connections'

type Review = {name:string;phone:string;ticket:string;method:'dialler'|'copy'}
export function NumberHandoff({session,id,snapshot,pause}:{session:string;id:string;snapshot:string;pause:()=>void}) {
  const [review,setReview] = useState<Review>()
  const [ready,setReady] = useState(false)
  const [message,setMessage] = useState('')
  const [busy,setBusy] = useState(false)
  const active = useRef(true)
  useEffect(()=>{active.current=true;return ()=>{active.current=false}},[])
  const path='/api/v1/sessions/'+session+'/connections'
  async function run(work:()=>Promise<void>) {
    setBusy(true); setMessage('')
    try {await work()} catch(e){setMessage(e instanceof Error?e.message:'Connection failed.'); setReview(undefined)}
    finally {setBusy(false)}
  }
  const choose=(method:Review['method'])=>run(async()=>{
    const data=await post(path,{business_id:id,snapshot,method})
    if(active.current){setReview(data);setReady(false)}
  })
  return <fieldset disabled={busy}><legend>Connect with this business</legend>
    {!review ? <><button onClick={()=>choose('dialler')}>Use phone dialler</button> <button onClick={()=>choose('copy')}>Copy number</button></> :
      <><p>{review.name} · {review.phone}</p><p>{review.method==='copy'?'Copy this listed number to your clipboard.':'Open your device dialler to place a separate call. Vaani cannot verify whether it connects.'}</p>
        {!ready ? <button onClick={()=>run(async()=>{
          await post(path+'/confirm',{ticket:review.ticket,confirm:true})
          if(active.current){pause();setReady(true)}
        })}>Confirm {review.method}</button> :
        <button onClick={()=>run(async()=>{
          const provider=review.method==='copy'?clipboard:dialler
          pause()
          await provider.connect(review.phone)
          setMessage(review.method==='copy'?'Number copied.':'Dialler handoff requested. If your device has no handler, use Copy number.')
          setReview(undefined)
        })}>{review.method==='copy'?'Copy confirmed number':'Open native dialler'}</button>}
        <button onClick={()=>setReview(undefined)}>Cancel</button></>}
      <p role="status">{message}</p></fieldset>
}
