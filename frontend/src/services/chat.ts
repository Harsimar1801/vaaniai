import { reviewProfile } from './profile'
import type { Language } from '../components/LanguageSelect'

import type { Source } from '../components/Sources'

export type Message = { role: 'user' | 'assistant'; content: string; sources?: Source[] }
type ChatRequest = {
  result_snapshot_id?: string | null
  previous_generation?: string
  played_chars?: number
  voice_reply?: boolean
  session_id: string
  request_id: string
  generation_id: string
  language: Language
  messages: Message[]
}

export class ChatError extends Error {
  constructor(message: string, public retryAfter = 0) { super(message) }
}

export async function streamChat(request: ChatRequest, signal: AbortSignal, onDelta: (text: string) => void, onSources?: (sources: Source[]) => void, onProgress?: (phase: 'searching' | 'verifying') => void) {
  const response = await fetch('/api/v1/chat', {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json', 'X-Vaani-Profile':'1', 'X-Vaani-Progress':onProgress ? '1' : '0' }, body: JSON.stringify(request),
  })
  if (!response.ok || !response.body) throw new ChatError('The chat request could not be started. Try again.')
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) throw new ChatError('The response ended early. Try again.')
      buffer += value
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''
      for (const line of lines) {
        if (!line) continue
        const event = JSON.parse(line)
        if (event.request_id !== request.request_id || event.generation_id !== request.generation_id) continue
        if (event.type === 'progress' && !signal.aborted && (event.code === 'searching' || event.code === 'verifying')) onProgress?.(event.code)
        if (event.type === 'profile' && !signal.aborted) reviewProfile(event.profile_command)
        if (event.type === 'sources') onSources?.(event.sources ?? [])
        if (event.type === 'delta' && typeof event.text === 'string') onDelta(event.text)
        if (event.type === 'error') throw new ChatError(event.message, event.retry_after)
        if (event.type === 'done') return
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined)
    reader.releaseLock()
  }
}
