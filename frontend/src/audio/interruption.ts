import type { TTSProvider } from './tts'

type Metric = 'onset-to-stop' | 'end-to-transcription' | 'transcription-to-response' | 'response-to-audio'

// Latest numeric timings only. No text, microphone samples or session identifiers.
export function measureVoice(metric: Metric, from?: number) {
  if (from === undefined) return
  const name = 'vaani:' + metric
  performance.clearMeasures(name)
  performance.measure(name, { start: from, end: performance.now() })
}

export class InterruptionController {
  id = ''
  version = 0
  playing = false
  awaitingResponse = false
  receipt?: { previous_generation: string; played_chars: number }
  private played = 0
  private hasResponse = false
  private abort?: AbortController

  constructor(private tts: TTSProvider) {}

  begin() {
    this.awaitingResponse = true
    this.version++
    this.id = crypto.randomUUID()
    this.abort = new AbortController()
    return this.abort
  }

  delivered() { this.hasResponse = true }

  boundary(text: string, utf16: number) {
    this.played = Array.from(text.slice(0, utf16)).length
  }

  stop(notify: (old: string) => void, onset?: number) {
    const old = this.id
    this.id = ''
    if (this.hasResponse && old) this.receipt = { previous_generation: old, played_chars: this.played }
    this.tts.cancel()
    if (this.playing) measureVoice('onset-to-stop', onset)
    this.playing = false
    this.awaitingResponse = false
    this.played = 0
    this.hasResponse = false
    this.abort?.abort()
    if (old) notify(old)
  }
}
