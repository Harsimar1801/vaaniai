import type { Language } from '../components/LanguageSelect'

export type VoiceOption = { voiceURI: string; name: string; lang: string }

export interface TTSProvider {
  voices(language: Language): VoiceOption[]
  speak(text: string, voice: VoiceOption, started: () => void, ended: (failed: boolean) => void, boundary?: (index: number) => void): void
  cancel(): void
}

export class BrowserTTS implements TTSProvider {
  private timer?: ReturnType<typeof setTimeout>
  private current?: SpeechSynthesisUtterance

  voices(language: Language) {
    const locales = language === 'hinglish' ? ['hi', 'en'] : [language.split('-')[0]]
    return (window.speechSynthesis?.getVoices() ?? []).filter(v =>
      v.localService && locales.includes(v.lang.toLowerCase().split(/[-_]/)[0])).sort((a,b) => {
        const target = language === 'hinglish' ? 'hi-in' : language.toLowerCase()
        const rank = (v:SpeechSynthesisVoice) => Number(v.lang.toLowerCase().replace('_','-') === target)
        return rank(b)-rank(a)
      })
  }

  speak(text: string, voice: VoiceOption, started: () => void, ended: (failed: boolean) => void, boundary?: (index: number) => void) {
    this.cancel()
    const utterance = new SpeechSynthesisUtterance(text)
    this.current = utterance
    const installed = window.speechSynthesis.getVoices().find(v => v.localService && v.voiceURI === voice.voiceURI)
    if (!installed) { this.current = undefined; ended(true); return }
    utterance.voice = installed
    utterance.lang = voice.lang
    utterance.rate = 0.96
    const finish = (failed: boolean) => {
      if (this.current !== utterance) return
      this.cancel()
      ended(failed)
    }
    utterance.onboundary = event => { if (this.current === utterance) boundary?.(event.charIndex) }
    utterance.onstart = () => {
      if (this.current !== utterance) return
      clearTimeout(this.timer)
      this.timer = setTimeout(() => finish(true), 120000)
      started()
    }
    utterance.onend = () => finish(false)
    utterance.onerror = () => finish(true)
    this.timer = setTimeout(() => finish(true), 8000)
    try { window.speechSynthesis.speak(utterance) } catch { finish(true) }
  }

  cancel() {
    clearTimeout(this.timer)
    if (this.current) {
      this.current.onboundary = this.current.onstart = this.current.onend = this.current.onerror = null
      this.current = undefined
      window.speechSynthesis?.cancel()
    }
  }
}
