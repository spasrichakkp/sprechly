/* Playing Mira's PCM audio: output chain, level metering and clearing on interruption. */

export const playback = {
  playPCM(base64) {
    if (this.audioContext.state === 'suspended') {
      this.audioContext.resume().catch(error => console.warn('[MiraLive] AudioContext resume failed:', error));
    }
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
    // Preserve a split 16-bit sample at an arbitrary network chunk boundary.
    const joined = new Uint8Array(bytes.length + (this.pcmCarry == null ? 0 : 1));
    if (this.pcmCarry != null) joined[0] = this.pcmCarry;
    joined.set(bytes, this.pcmCarry == null ? 0 : 1);
    this.pcmCarry = joined.length % 2 ? joined[joined.length - 1] : null;
    const count = Math.floor(joined.length / 2);
    if (!count) return;
    const buffer = this.audioContext.createBuffer(1, count, 24000);
    const samples = buffer.getChannelData(0);
    const view = new DataView(joined.buffer);
    for (let i = 0; i < count; i++) samples[i] = view.getInt16(i * 2, true) / 32768;
    const source = this.audioContext.createBufferSource();
    source.buffer = buffer;
    source.connect(this.analyser);
    const at = Math.max(this.audioContext.currentTime + 0.015, this.nextAudioTime || 0);
    this.nextAudioTime = at + buffer.duration;
    this.sources.add(source);
    source.onended = () => {
      this.sources.delete(source);
      source.disconnect();
      this.finishPlaybackIfDone();
    };
    source.start(at);
  },

  connectOutputChain() {
    if (!this.analyser || !this.audioContext) return;
    const gain = this.audioContext.createGain?.();
    if (!gain) {
      this.analyser.connect(this.audioContext.destination);
      return;
    }

    // Use the same final output gain and Edge TTS volume as Wiederholen.
    gain.gain.value = 1.35;
    gain.connect(this.audioContext.destination);
    this.analyser.connect(gain);
    this.playbackGain = gain;
    this.playbackCompressor = null;
  },

  disconnectOutputChain() {
    for (const node of [this.playbackGain, this.playbackCompressor]) {
      try { node?.disconnect(); } catch (_) { /* already disconnected */ }
    }
    this.playbackGain = null;
    this.playbackCompressor = null;
  },

  finishPlaybackIfDone() {
    if (this.outputDone && !this.sources.size && this.active && !this.userSpeaking) {
      this.send({ type: 'played', turn_id: this.turnId });
      this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
    }
  },

  measureOutput() {
    if (!this.active || !this.analyser) return;
    this.analyser.getFloatTimeDomainData(this.meter);
    const rms = Math.sqrt(this.meter.reduce((sum, value) => sum + value * value, 0) / this.meter.length);
    this.app.voice.setLiveAudioLevel?.(rms);
    if (rms > 0.008 && !this.userSpeaking) {
      if (this.app.voice.currentState !== 'speaking') this.setStatus('speaking', 'Mira spricht');
      if (!this.firstAudioMeasured && this.replyStartedAt != null) {
        this.firstAudioMeasured = true;
        const seconds = (performance.now() - this.replyStartedAt) / 1000;
        document.getElementById('live-latency').textContent = `${seconds.toFixed(2)} s Antwortstart`;
      }
    }
  },

  clearOutput() {
    this.outputDone = false;
    for (const source of this.sources) {
      source.onended = null;
      try { source.stop(); source.disconnect(); } catch (_) { /* already stopped */ }
    }
    this.sources.clear();
    this.nextAudioTime = 0;
    this.pcmCarry = null;
    this.app.voice.setLiveAudioLevel?.(0);
  },
};
