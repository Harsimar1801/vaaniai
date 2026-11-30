import { afterEach, expect, it, vi } from 'vitest'
import { Segmenter } from './segmentation'
import { Microphone } from './capture'
import { BrowserTTS } from './tts'

afterEach(() => vi.unstubAllGlobals())

it('keeps silence local, bounds pre-roll, ends at a pause and resets partial audio', () => {
  const start = vi.fn(), audio = vi.fn(), end = vi.fn()
  const vad = new Segmenter(start, audio, end)
  const silence = new Int16Array(320), speech = new Int16Array(320).fill(3000)
  for (let i = 0; i < 100; i++) vad.push(silence)
  expect(audio).not.toHaveBeenCalled()
  for (let i = 0; i < 3; i++) vad.push(speech)
  expect(start).toHaveBeenCalledOnce()
  expect(audio).toHaveBeenCalledTimes(10)
  for (let i = 0; i < 32; i++) vad.push(silence)
  expect(end).toHaveBeenCalledOnce()
  for (let i = 0; i < 1000; i++) vad.push(speech)
  expect(end).toHaveBeenCalledTimes(2)
  vad.push(speech); vad.reset(); vad.push(speech); vad.push(speech)
  expect(vad.active).toBe(false)
})

it('reports microphone permission denial', async () => {
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: vi.fn().mockRejectedValue(new DOMException('', 'NotAllowedError')) } })
  await expect(new Microphone().start(vi.fn(), vi.fn())).rejects.toThrow('permission was denied')
})

it('stops a track acquired after the call ended', async () => {
  let resolve!: (stream: unknown) => void
  const acquiring = new Promise(done => { resolve = done })
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: () => acquiring } })
  const mic = new Microphone()
  const pending = mic.start(vi.fn(), vi.fn())
  mic.close()
  const stop = vi.fn()
  resolve({ getTracks: () => [{ stop }] })
  await pending
  expect(stop).toHaveBeenCalledOnce()
})

it('filters voices by language and reports synthesis errors for captions', () => {
  const voice = { localService: true, lang: 'ta-IN' } as SpeechSynthesisVoice
  vi.stubGlobal('SpeechSynthesisUtterance', class {})
  vi.stubGlobal('speechSynthesis', {
    getVoices: () => [voice, { localService: false, lang: 'ta-IN' }],
    speak: (u: SpeechSynthesisUtterance) => u.onerror?.call(u, {} as SpeechSynthesisErrorEvent), cancel: vi.fn(),
  })
  const tts = new BrowserTTS()
  expect(tts.voices('ta-IN')).toEqual([voice])
  expect(tts.voices('hi-IN')).toEqual([])
  const ended = vi.fn()
  tts.speak('hello', voice, vi.fn(), ended)
  expect(ended).toHaveBeenCalledWith(true)
})

it('filters residual playback and short transients while retaining pre-roll', () => {
  const start = vi.fn(), frames = vi.fn(), end = vi.fn()
  const vad = new Segmenter(start, frames, end, 6)
  const echo = new Int16Array(320).fill(350)
  const voice = new Int16Array(320).fill(3500)
  for (let i = 0; i < 15; i++) vad.push(echo, true)
  for (let i = 0; i < 4; i++) vad.push(voice, true)
  vad.push(echo, true)
  expect(start).not.toHaveBeenCalled()
  for (let i = 0; i < 10; i++) vad.push(voice, true)
  expect(start).toHaveBeenCalledOnce()
  expect(frames).toHaveBeenCalledTimes(16)
  for (let i = 0; i < 6; i++) vad.push(new Int16Array(320))
  expect(end).toHaveBeenCalledOnce()
})


it('ignores brief sounds while a response is pending and retains sustained interruption audio', () => {
  const start = vi.fn(), audio = vi.fn()
  const vad = new Segmenter(start, audio, vi.fn())
  const burst = new Int16Array(320).fill(3500), silence = new Int16Array(320)
  for (let i = 0; i < 9; i++) vad.push(burst, true)
  vad.push(silence, true)
  expect(start).not.toHaveBeenCalled()
  for (let i = 0; i < 10; i++) vad.push(burst, true)
  expect(start).toHaveBeenCalledOnce()
  expect(audio).toHaveBeenCalledTimes(16)
})
