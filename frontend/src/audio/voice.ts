import { profileRequest, reviewProfile, type ProfileCommand } from '../services/profile'
import type { Source } from '../components/Sources'
import type { Language } from '../components/LanguageSelect'
import { streamChat } from '../services/chat'
import type { Phase } from '../store/call'
import { InterruptionController, measureVoice } from './interruption'
import { Microphone } from './capture'
import { Segmenter } from './segmentation'
import { BrowserTTS, type TTSProvider } from './tts'

type VoiceEvent = {
  profile_command?: ProfileCommand
  type: 'profile' | 'session_started' | 'audio_received' | 'speech_started' | 'speech_ended' | 'processing' |
    'searching' | 'verifying' | 'sources' | 'transcription' | 'ai_response' | 'speaking' | 'error' | 'session_ended'
  generation_id: string
  text?: string
  sources?: Source[]
  final?: boolean
  language?: Language
}
type Callbacks = {
  phase: (phase: Exclude<Phase, 'disconnected'>) => void
  caption: (user: string, answer: string) => void
  notice: (value: string) => void
  mic: (enabled: boolean) => void
  sources?: (items: Source[]) => void
  resultSnapshot?: () => string | null
  refreshLocation?: () => void
}

export class VoiceCall {
  language: Language
  autoDetect = true
  voiceURI = ''
  muted = false
  private socket?: WebSocket
  private microphone?: Microphone
  private turns: InterruptionController
  private endedAt?: number
  private transcribedAt?: number
  private responseAt?: number
  private detected?: Language
  private get generation() { return this.turns.id }
  private question = ''
  private answer = ''
  private segmenter = new Segmenter(
    onset => {
      this.interrupt(onset)
      this.turns.begin()
      this.question = this.answer = ''
      this.ui.caption('', '')
      this.ui.notice('')
      this.control('speech_started')
    },
    frame => {
      if (this.socket && this.socket.bufferedAmount > 64000) {
        this.disconnect('Connection too slow for microphone audio. Reconnect or type below.')
      } else if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(frame.buffer as ArrayBuffer)
    },
    () => { this.endedAt = performance.now(); this.control('speech_ended') },
    Math.max(5, Math.min(100, Number(import.meta.env.VITE_VAD_SILENCE_FRAMES) || 32)),
  )

  constructor(private id: string, language: Language, private ui: Callbacks,
              readonly tts: TTSProvider = new BrowserTTS()) { this.language = language; this.turns = new InterruptionController(tts) }

  private control(type: string, id = this.generation) {
    if (this.socket?.readyState === WebSocket.OPEN && id)
      this.socket.send(JSON.stringify({ type, generation_id: id, result_snapshot_id: this.ui.resultSnapshot?.(), version: this.turns.version, ...this.turns.receipt, language: this.language, auto_detect: this.autoDetect }))
  }

  connect() {
    if (this.socket) return
    this.ui.notice('Connecting microphone…')
    this.ui.phase('connecting')
    const url = new URL('/ws/voice', location.href)
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    const socket = new WebSocket(url)
    this.socket = socket
    socket.onopen = () => socket.send(JSON.stringify({ type: 'join', session_id: this.id }))
    socket.onclose = () => this.disconnect('Voice disconnected. Reconnect or type below.')
    socket.onerror = () => this.disconnect('Could not connect voice. Reconnect or type below.')
    let readback: {generation:string; reply:Promise<string>} | undefined
    socket.onmessage = async e => {
      const event: VoiceEvent = JSON.parse(e.data)
      if (event.type === 'session_started') {
        const microphone = new Microphone()
        this.microphone = microphone
        this.ui.notice('Allow microphone access to speak, or type below.')
        try {
          await microphone.start(frame => {
            if (this.socket === socket && !this.muted) this.segmenter.push(frame, this.turns.playing || this.turns.awaitingResponse)
          }, () => this.disconnect('Microphone disconnected. Reconnect or type below.'))
          if (this.socket !== socket) return
          microphone.mute(this.muted)
          this.ui.mic(true)
          this.ui.phase('listening')
          this.ui.notice('')
        } catch (error) {
          if (this.socket === socket) this.disconnect(error instanceof Error ? error.message : 'Microphone unavailable.')
        }
        return
      }
      if (event.type === 'error' && !this.microphone && !this.generation) {
        this.disconnect(event.text || 'Could not start voice.')
        return
      }
      if (event.generation_id !== this.generation) return
      if (event.type === 'profile' && event.profile_command) {
        reviewProfile(event.profile_command)
        if (event.profile_command.action === 'view') {
          readback = {generation:event.generation_id, reply:profileRequest('GET', undefined, true)
            .then(data=>data.readback as string).catch(()=>'Your saved preferences could not be read.')}
        }
      }
      if (event.type === 'error') {
        this.ui.refreshLocation?.()
        this.turns.awaitingResponse = false
      this.ui.notice(event.text || 'Voice request failed.')
        this.ui.phase('listening')
      } else if (event.type === 'processing') this.ui.phase('processing')
      else if (event.type === 'searching' || event.type === 'verifying') this.ui.phase(event.type)
      else if (event.type === 'transcription') {
        measureVoice('end-to-transcription', this.endedAt)
        this.transcribedAt = performance.now()
        this.detected = event.language
        this.question = event.text ?? ''
        this.ui.caption(this.question, '')
      } else if (event.type === 'sources') this.ui.sources?.(event.sources ?? [])
      else if (event.type === 'ai_response') {
        if (readback?.generation === event.generation_id) {
          if (!event.final) return
          const reply = await readback.reply
          if (this.socket !== socket || this.generation !== event.generation_id) return
          event.text = reply
          readback = undefined
        }
        if (event.text && this.responseAt === undefined) {
          this.responseAt = performance.now()
          measureVoice('transcription-to-response', this.transcribedAt)
        }
        this.turns.delivered()
        this.answer += event.text ?? ''
        this.ui.caption(this.question, this.answer)
        if (event.final) {
          this.ui.refreshLocation?.()
          this.play()
        }
      }
    }
  }

  private play() {
    const voices = this.tts.voices(this.detected ?? this.language)
    const voice = voices.find(v => v.voiceURI === this.voiceURI) ?? voices[0]
    if (!voice) {
      this.ui.notice('No matching device voice is available. Read the reply below.')
      this.turns.awaitingResponse = false
      this.ui.phase('listening')
      return
    }
    const generation = this.generation
    this.turns.playing = true
    this.turns.awaitingResponse = false
    this.tts.speak(this.answer, voice, () => {
      if (generation !== this.generation) return
      this.turns.playing = true
      measureVoice('response-to-audio', this.responseAt)
      this.control('speaking')
      this.ui.phase('speaking')
    }, failed => {
      if (generation !== this.generation) return
      this.turns.playing = false
      if (!failed) this.turns.boundary(this.answer, this.answer.length)
      if (failed) this.ui.notice('Playback failed. Read the reply below.')
      this.ui.phase('listening')
    }, index => { if (generation === this.generation) this.turns.boundary(this.answer, index) })
  }

  async type(text: string) {
    this.interrupt()
    this.segmenter.reset()
    const controller = this.turns.begin()
    this.question = text
    this.answer = ''
    this.ui.notice('')
    this.ui.caption(text, '')
    this.ui.phase('processing')
    try {
      await streamChat({ result_snapshot_id: this.ui.resultSnapshot?.(), voice_reply: true, ...this.turns.receipt, session_id: this.id, generation_id: this.generation, request_id: crypto.randomUUID(),
        language: this.language, messages: [{ role: 'user', content: text }] }, controller.signal, delta => {
        if (!controller.signal.aborted) { this.turns.delivered(); this.responseAt ??= performance.now(); this.answer += delta; this.ui.caption(text, this.answer) }
      }, items => { if (!controller.signal.aborted) this.ui.sources?.(items) }, phase => { if (!controller.signal.aborted) this.ui.phase(phase) })
      if (!controller.signal.aborted) {
        this.ui.refreshLocation?.()
        this.play()
      }
    } catch (error) {
      if (!controller.signal.aborted) {
        this.ui.refreshLocation?.()
        this.turns.awaitingResponse = false
        this.ui.notice(error instanceof Error ? error.message : 'Could not send message.')
        this.ui.phase('listening')
      }
    }
  }

  interrupt(onset?: number) {
    this.ui.sources?.([])
    this.turns.stop(old => this.control('cancel', old), onset)
    this.endedAt = this.transcribedAt = this.responseAt = undefined
    this.detected = undefined
    this.ui.phase('listening')
  }

  locationChanged() {
    this.interrupt()
    this.segmenter.reset()
  }

  configure(language: Language, autoDetect: boolean) {
    this.interrupt()
    this.segmenter.reset()
    this.language = language
    this.autoDetect = autoDetect
  }

  mute(value: boolean) {
    this.muted = value
    this.microphone?.mute(value)
    if (value) {
      if (this.segmenter.active) this.control('cancel')
      this.segmenter.reset()
    }
  }

  private disconnect(message: string) {
    this.close()
    this.ui.mic(false)
    this.ui.phase('listening')
    this.ui.notice(message)
  }

  close() {
    this.interrupt()
    this.segmenter.reset()
    this.microphone?.close()
    this.microphone = undefined
    if (this.socket) {
      this.socket.onclose = this.socket.onerror = this.socket.onmessage = this.socket.onopen = null
      this.socket.close()
      this.socket = undefined
    }
  }
}
