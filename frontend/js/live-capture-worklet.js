/* Capture small PCM16 frames on the audio thread. Nothing is recorded to disk. */
class MiraCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.size = Math.round(sampleRate / 50);
    this.frame = new Int16Array(this.size);
    this.offset = 0;
    this.energy = 0;
  }

  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input) return true;
    for (const raw of input) {
      const sample = Math.max(-1, Math.min(1, raw));
      this.frame[this.offset++] = sample * (sample < 0 ? 32768 : 32767);
      this.energy += sample * sample;
      if (this.offset === this.size) {
        const buffer = this.frame.buffer;
        this.port.postMessage({ pcm: buffer, rms: Math.sqrt(this.energy / this.size) }, [buffer]);
        this.frame = new Int16Array(this.size);
        this.offset = 0;
        this.energy = 0;
      }
    }
    return true;
  }
}
registerProcessor('mira-capture', MiraCapture);
