import type { Language } from '../components/LanguageSelect'

export const phases = ['connecting', 'listening', 'processing', 'searching', 'verifying', 'speaking', 'disconnected'] as const
export type Phase = typeof phases[number]

export type Call = {
  phase: Phase
  startedAt: number
  endedAt: number | null
  muted: boolean
  captions: boolean
  language: Language
  text: string
  results: boolean
  paused: boolean
  revision: number
}

type Event =
  | { type: 'live'; phase: Exclude<Phase, 'disconnected'> }
  | { type: 'start'; now: number }
  | { type: 'end'; now: number }
  | { type: 'scenario'; phase: Exclude<Phase, 'disconnected'> }
  | { type: 'advance'; revision: number }
  | { type: 'submit'; text: string }
  | { type: 'language'; value: Language }
  | { type: 'mute' | 'captions' | 'location' | 'resume' }

export function startCall(language: Language, now: number): Call {
  return { phase: 'connecting', startedAt: now, endedAt: null, muted: false,
    captions: false, language, text: '', results: false, paused: false, revision: 0 }
}

const nextPhase = {
  connecting: 'listening', listening: 'listening', processing: 'searching',
  verifying: 'speaking', searching: 'speaking', speaking: 'listening', disconnected: 'disconnected',
} as const

export const phaseDelay = { connecting: 900, processing: 700, searching: 850, verifying: 700, speaking: 2400 }

export function callReducer(call: Call, event: Event): Call {
  if (event.type === 'start') return { ...startCall(call.language, event.now), revision: call.revision + 1 }
  if (call.phase === 'disconnected') return call

  switch (event.type) {
    case 'live':
      return { ...call, phase: event.phase }
    case 'end':
      return { ...call, phase: 'disconnected', endedAt: event.now, text: '', results: false,
        muted: false, captions: false, revision: call.revision + 1 }
    case 'scenario':
      return { ...call, phase: event.phase, paused: true, results: false, text: '', revision: call.revision + 1 }
    case 'resume':
      return { ...call, paused: false }
    case 'advance':
      if (call.paused || event.revision !== call.revision) return call
      return { ...call, phase: nextPhase[call.phase], results: call.results || call.phase === 'searching',
        revision: call.revision + 1 }
    case 'submit':
      if (call.phase === 'connecting' || !event.text.trim()) return call
      return { ...call, phase: 'processing', text: event.text.trim(), results: false,
        paused: false, revision: call.revision + 1 }
    case 'location':
    case 'language':
      return { ...call, language: event.type === 'language' ? event.value : call.language,
        phase: call.phase === 'connecting' ? 'connecting' : 'listening',
        text: '', results: false, paused: false, revision: call.revision + 1 }
    case 'mute':
      return { ...call, muted: !call.muted }
    case 'captions':
      return { ...call, captions: !call.captions }
  }
}

export function callDuration(call: Call, now: number) {
  const seconds = Math.floor(Math.max(0, (call.endedAt ?? now) - call.startedAt) / 1000)
  return [Math.floor(seconds / 60), seconds % 60].map(number => String(number).padStart(2, '0')).join(':')
}
