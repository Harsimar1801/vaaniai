import {expect,test,type Page} from '@playwright/test'

async function tone(page:Page){
  await page.addInitScript(()=>{
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      const ctx=new AudioContext()
      const source=ctx.createOscillator()
      const dest=ctx.createMediaStreamDestination()
      source.connect(dest);source.start()
      await ctx.resume()
      return dest.stream
    }})
  })
}
async function hearsAudio(page:Page){
  return page.locator('audio').evaluate(async el=>{
    const stream=el.srcObject as MediaStream
    if(!stream?.getAudioTracks().length)return false
    const ctx=new AudioContext()
    await ctx.resume()
    const source=ctx.createMediaStreamSource(stream)
    const meter=ctx.createAnalyser()
    source.connect(meter)
    await new Promise(r=>setTimeout(r,180))
    const samples=new Uint8Array(meter.fftSize)
    meter.getByteTimeDomainData(samples)
    await ctx.close()
    return samples.some(v=>Math.abs(v-128)>5)
  })
}

test('two independent browsers exchange audible WebRTC tracks and disconnect',async({page,browser,baseURL})=>{
  const context=await browser.newContext()
  try{
    const receiver=await context.newPage()
    await tone(page);await tone(receiver)
    await page.goto(baseURL+'/#transfer')
    await page.getByRole('button',{name:'Confirm controlled receiver'}).click()
    const link=await page.getByLabel('Private receiver link').inputValue()
    await receiver.goto(link)
    await receiver.getByRole('button',{name:'Join private receiver'}).click()
    await receiver.getByRole('button',{name:'Accept audio connection'}).click()
    for(const peer of [page,receiver]){
      await expect(peer.getByRole('status')).toHaveText('connected',{timeout:20000})
      await expect.poll(()=>hearsAudio(peer)).toBe(true)
    }
    await receiver.getByRole('button',{name:'Disconnect'}).click()
    await expect(page.getByRole('status')).toHaveText('disconnected')
    await page.getByRole('link',{name:'Return to Vaani'}).click()
    await expect(page.getByRole('link',{name:'Start a Call'})).toBeVisible()
  }finally{await context.close()}
})

test('copying a listing requires reviewing and confirming the current destination',async({page})=>{
  const number='+12025550123'
  const sid='a3a49bdb-740b-4ad5-9141-bac725128010'
  let confirmations=0
  await page.route('**/api/v1/sessions',r=>r.fulfill({json:{session_id:sid}}))
  await page.route('**/businesses',r=>r.fulfill({json:{snapshot:sid,total:1,status:'Fixture listings',
    results:[{business_id:'fixture:1',name:'Fictional Studio',phone:number,sources:[],retrieved_at:'2026-11-29T12:00:00Z',
      conflicts:[],ranking_reasons:[]}]}}))
  const reviewed={method:'copy',name:'Fictional Studio',phone:number,ticket:'fixture-ticket'}
  await page.route('**/connections',r=>{
    expect(r.request().postDataJSON()).toEqual({business_id:'fixture:1',snapshot:sid,method:'copy'})
    return r.fulfill({json:reviewed})
  })
  await page.route('**/connections/confirm',r=>{confirmations++;return r.fulfill({json:reviewed})})
  await page.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:{
    writeText:async(value:string)=>{document.body.dataset.copied=value}}}))
  await page.goto('/#chat')
  await page.getByRole('button',{name:'Copy number',exact:true}).click()
  await page.getByRole('button',{name:'Cancel',exact:true}).click()
  expect(confirmations).toBe(0)
  await page.getByRole('button',{name:'Copy number',exact:true}).click()
  await page.getByRole('button',{name:'Confirm copy'}).click()
  await page.getByRole('button',{name:'Copy confirmed number'}).click()
  await expect(page.locator('body')).toHaveAttribute('data-copied',number)
  expect(confirmations).toBe(1)
})
