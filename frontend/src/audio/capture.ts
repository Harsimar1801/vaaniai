export class Microphone {
  private stream?: MediaStream
  private context?: AudioContext
  private node?: AudioWorkletNode
  private closed = false

  async start(frame: (pcm: Int16Array) => void, lost: () => void) {
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('Microphone access requires HTTPS or localhost.')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: {
        channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true,
      } })
      if (this.closed) { stream.getTracks().forEach(track => track.stop()); return }
      this.stream = stream
      for (const track of stream.getAudioTracks()) track.onended = lost
      const context = new AudioContext({ sampleRate: 16000 })
      this.context = context
      if (context.sampleRate !== 16000) throw new Error('This browser cannot capture at 16 kHz. Try typing.')
      await context.audioWorklet.addModule('/pcm-worklet.js')
      if (this.closed) return
      const node = new AudioWorkletNode(context, 'vaani-pcm', { channelCount: 1, channelCountMode: 'explicit' })
      this.node = node
      node.port.onmessage = e => {
        if (!this.closed) frame(new Int16Array(e.data))
        node.port.postMessage('ack')
      }
      context.createMediaStreamSource(stream).connect(node)
      node.connect(context.destination) // The processor writes silence to its output.
      let timer: ReturnType<typeof setTimeout> | undefined
      try {
        await Promise.race([context.resume(), new Promise<never>((_, reject) => {
          timer = setTimeout(() => reject(new Error('Audio is paused. Tap Enable microphone to retry.')), 4000)
        })])
      } finally { clearTimeout(timer) }
    } catch (error) {
      this.close()
      if (error instanceof DOMException && error.name === 'NotAllowedError')
        throw new Error('Microphone permission was denied. Allow it in browser settings or type below.')
      throw error
    }
  }
  mute(value: boolean) {
    this.stream?.getAudioTracks().forEach(track => { track.enabled = !value })
  }
  close() {
    this.closed = true
    this.stream?.getTracks().forEach(track => { track.onended = null; track.stop() })
    this.stream = undefined
    if (this.node) {
      this.node.port.onmessage = null
      this.node.port.close()
      this.node.disconnect()
      this.node = undefined
    }
    if (this.context && this.context.state !== 'closed') void this.context.close().catch(() => {})
    this.context = undefined
  }
}
