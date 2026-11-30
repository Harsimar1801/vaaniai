import { expect, test } from '@playwright/test'

test('a synthetic microphone phrase reaches the worklet, socket, captions and speech output', async ({ page }) => {
  await page.addInitScript(() => {
    let interruptTone: () => void
    let plays = 0
    const synth = new EventTarget()
    Object.assign(synth, {
      getVoices: () => [{ voiceURI: 'fixture', name: 'Test device voice', lang: 'en-IN', localService: true }],
      speak: (u: SpeechSynthesisUtterance) => {
        document.body.dataset.spoken = u.text
        u.onstart?.call(u, {} as SpeechSynthesisEvent)
        if (++plays < 3) {
          u.onboundary?.call(u, {charIndex: 9} as SpeechSynthesisEvent)
          setTimeout(interruptTone, 80)
        } else {
          setTimeout(() => u.onend?.call(u, {} as SpeechSynthesisEvent), 30)
        }
      }, cancel() {
        const started = Number(document.body.dataset.syntheticOnset)
        if (started) {
          document.body.dataset.stopLatency = String(performance.now() - started)
          delete document.body.dataset.syntheticOnset
        }
      },
    })
    Object.defineProperty(window, 'speechSynthesis', { value: synth })
    Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: class { constructor(public text: string) {} } })
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', { value: async () => {
      const context = new AudioContext({ sampleRate: 48000 })
      const output = context.createMediaStreamDestination()
      interruptTone = () => {
        const tone = context.createOscillator()
        tone.connect(output)
        document.body.dataset.syntheticOnset = String(performance.now())
        tone.start()
        tone.stop(context.currentTime + 0.4)
      }
      const osc = context.createOscillator()
      osc.connect(output)
      await context.resume()
      // Allow the recorder to attach before emitting a synthetic test tone.
      osc.start(context.currentTime + 0.75)
      osc.stop(context.currentTime + 1.25)
      Object.assign(window, { fixtureTrack: output.stream.getAudioTracks()[0] })
      return output.stream
    } })
  })
  await page.route('**/api/v1/sessions', route => route.fulfill({status:201, json:{session_id:'e5825056-810a-48ab-a419-b13909ee1a25'}}))
  await page.route('**/api/v1/sessions/*', route => route.fulfill({status:204}))
  let frames = 0
  let replies = 0
  await page.routeWebSocket('**/ws/voice', ws => ws.onMessage(message => {
    if (typeof message !== 'string') {
      expect(message.byteLength).toBe(640)
      frames++
      return
    }
    const cmd = JSON.parse(message)
    const send = (type: string, fields = {}) => ws.send(JSON.stringify({type, generation_id:cmd.generation_id || 'join', ...fields}))
    if (cmd.type === 'join') send('session_started')
    if (cmd.type === 'cancel') {
      send('ai_response', {text:'Obsolete answer', final:true})
    }
    if (cmd.type === 'speech_ended') {
      if (replies) expect(cmd.played_chars).toBe(9)
      replies++
      send('processing')
      send('transcription', {text:'Synthetic question',language:'en-IN'})
      send('ai_response', {text:'Synthetic answer ' + replies,final:false})
      send('ai_response', {final:true})
    }
  }))
  await page.goto('/')
  await page.getByRole('link', {name:'Start a Call'}).click()
  await expect(page.getByText('Synthetic answer 3', {exact:false})).toBeVisible({timeout:12000})
  await expect.poll(() => page.evaluate(() => document.body.dataset.spoken)).toBe('Synthetic answer 3')
  expect(replies).toBe(3)
  await expect(page.getByText('Obsolete answer')).toHaveCount(0)
  const timings = await page.evaluate(() => Object.fromEntries(performance.getEntriesByType('measure')
    .filter(m => m.name.startsWith('vaani:')).map(m => [m.name, Math.round(m.duration)])))
  const sourceToCancel = await page.evaluate(() => Number(document.body.dataset.stopLatency))
  console.log('Synthetic voice timings (ms)', timings, 'tone scheduling to cancel', sourceToCancel)
  expect(sourceToCancel).toBeGreaterThan(0)
  expect(sourceToCancel).toBeLessThan(250)
  expect(timings['vaani:onset-to-stop']).toBeLessThan(250)
  expect(frames).toBeGreaterThan(32)
  await page.getByRole('button', {name:'Mute',exact:true}).click()
  await expect(page.getByText('Microphone muted')).toBeVisible()
  await page.getByRole('button', {name:'End call'}).click()
  await expect(page.getByRole('heading', {name:'Thanks for talking with Vaani.'})).toBeVisible()
  await page.getByRole('link', {name:'Return to home'}).click()
  await expect(page).toHaveURL(/#home$/)
  expect(await page.evaluate(() => (window as unknown as {fixtureTrack: MediaStreamTrack}).fixtureTrack.readyState)).toBe('ended')
})

test('denied microphone keeps typed turns in the same live session', async ({page, request}) => {
  test.skip(!process.env.PLAYWRIGHT_BASE_URL, 'Uses the running Compose websocket and session routes')
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {value: async () => {
      throw new DOMException('Denied in this test', 'NotAllowedError')
    }})
  })
  let joined = ''
  await page.route('**/api/v1/chat', route => {
    const body = route.request().postDataJSON()
    joined = body.session_id
    const ids = {request_id: body.request_id, generation_id: body.generation_id}
    return route.fulfill({contentType:'application/x-ndjson',body:
      JSON.stringify({...ids,type:'delta',text:'Typed fixture answer'}) + '\n' +
      JSON.stringify({...ids,type:'done'}) + '\n'})
  })
  await page.goto('/')
  await page.getByRole('link', {name:'Start a Call'}).click()
  await expect(page.getByText(/Microphone permission was denied/)).toBeVisible()
  await page.getByLabel('Type instead').fill('Typed fixture question')
  await page.getByRole('button', {name:'Send'}).click()
  await expect(page.getByText(/Typed fixture answer/)).toBeVisible()
  expect((await request.get('/api/v1/sessions/' + joined)).status()).toBe(200)
  await page.getByRole('button', {name:'End call'}).click()
  await expect(page.getByRole('heading', {name:'Thanks for talking with Vaani.'})).toBeVisible()
  expect((await request.get('/api/v1/sessions/' + joined)).status()).toBe(404)
  await page.getByRole('link', {name:'Return to home'}).click()
  await expect(page).toHaveURL(/#home$/)
})
