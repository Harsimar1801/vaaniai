// The AudioContext resamples the input to 16 kHz before this mono processor.
class PCMRecorder extends AudioWorkletProcessor {
  constructor() {
    super()
    this.frame = new Int16Array(320)
    this.offset = 0
    this.pending = 0
    this.port.onmessage = () => { this.pending = Math.max(0, this.pending - 1) }
  }
  process(inputs) {
    for (const value of inputs[0]?.[0] ?? []) {
      const sample = Math.max(-1, Math.min(1, value))
      this.frame[this.offset++] = Math.round(sample * (sample < 0 ? 32768 : 32767))
      if (this.offset === 320) {
        if (this.pending < 8) {
          this.port.postMessage(this.frame.buffer, [this.frame.buffer])
          this.pending++
          this.frame = new Int16Array(320)
        }
        this.offset = 0
      }
    }
    return true
  }
}
registerProcessor('vaani-pcm', PCMRecorder)
