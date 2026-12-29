class PcmCaptureProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super()
    this.inputRate = sampleRate
    this.targetRate = 16000
    this.pending = []
    this.targetFrameCount = Math.round(this.inputRate * 0.1)
    this.port.onmessage = (event) => {
      if (event.data?.type === 'reset') this.pending = []
    }
  }

  process(inputs) {
    const channel = inputs[0]?.[0]
    if (!channel) return true

    for (let i = 0; i < channel.length; i += 1) this.pending.push(channel[i])

    while (this.pending.length >= this.targetFrameCount) {
      const frame = this.pending.splice(0, this.targetFrameCount)
      const ratio = this.inputRate / this.targetRate
      const outputLength = Math.floor(frame.length / ratio)
      const pcm = new Int16Array(outputLength)

      for (let i = 0; i < outputLength; i += 1) {
        const sourcePosition = i * ratio
        const lower = Math.floor(sourcePosition)
        const upper = Math.min(lower + 1, frame.length - 1)
        const fraction = sourcePosition - lower
        const sample = frame[lower] * (1 - fraction) + frame[upper] * fraction
        const clipped = Math.max(-1, Math.min(1, sample))
        pcm[i] = clipped < 0 ? clipped * 0x8000 : clipped * 0x7fff
      }

      // Transfer raw PCM to the main thread; btoa is unavailable in AudioWorkletGlobalScope.
      this.port.postMessage({ type: "pcm", data: pcm.buffer }, [pcm.buffer])
    }

    return true
  }
}

registerProcessor('pcm-capture-processor', PcmCaptureProcessor)
