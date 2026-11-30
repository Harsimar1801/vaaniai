// One 320-sample frame represents 20 ms at 16 kHz.
export class Segmenter {
  private preRoll: Int16Array[] = []
  private voiced = 0
  private quiet = 0
  private frames = 0

  private floor = 80
  private onset = 0

  constructor(private start: (onset: number) => void, private audio: (frame: Int16Array) => void, private end: () => void,
              private silenceFrames = 32) {}

  push(frame: Int16Array, playback = false) {
    let energy = 0
    for (const sample of frame) energy += sample * sample
    const rms = Math.sqrt(energy / frame.length)
    const threshold = Math.max(playback ? 1200 : 320, this.floor * (playback ? 4 : 2.5))
    const speech = rms > threshold
    if (!playback && !speech && !this.frames) this.floor = 0.96 * this.floor + 0.04 * Math.min(rms, 900)
    if (!this.frames) {
      this.preRoll.push(frame)
      if (this.preRoll.length > (playback ? 16 : 10)) this.preRoll.shift()
      if (speech && !this.voiced) this.onset = performance.now() - 20
      this.voiced = speech ? this.voiced + 1 : 0
      if (this.voiced < (playback ? 10 : 3)) return
      this.start(this.onset)
      this.frames = this.preRoll.length
      this.preRoll.forEach(this.audio)
      this.preRoll = []
    } else {
      this.audio(frame)
      this.frames++
    }
    this.quiet = speech ? 0 : this.quiet + 1
    if (this.quiet >= this.silenceFrames || this.frames >= 1000) {
      this.reset()
      this.end()
    }
  }
  get active() { return this.frames > 0 }

  reset() {
    this.preRoll = []
    this.frames = this.voiced = this.quiet = 0
  }
}
