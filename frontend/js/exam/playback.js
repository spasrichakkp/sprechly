/* Playing the practice call's PCM audio (Mira, examiner, announcements); interrupting and muting. */

export const examPlayback = {
  finishPlayback() {
    if (this.outputDone && !this.audioSources.size) {
      const openingFinished = this.awaitingOpening;
      this.awaitingOpening = false;
      this.partnerPresenting = false;
      if (this.examStage === 'done' && this.isExamRunning) {
        // The examiner has closed Teil 1: end the round and evaluate it.
        clearTimeout(this.stageDoneTimer);
        this.finishPracticeSession();
        return;
      }
      if (openingFinished && this.isExamRunning && !this.isTargetCoaching && !this.timerInterval) this.startTimer();
      this.app.voice.setState('listening');
      this.examStatusLabel.textContent = this.isTargetCoaching
        ? 'Du bist dran · Sprich einen ganzen Satz'
        : this.isMuted ? 'Mikrofon stummgeschaltet' : 'Du bist dran';
      this.markRoomSpeaker();
      this.armStallTimer();
    }
  },

  // `cue` says who is heard: Mira, the examiner or the announcement of a new part.
  playPCM(base64, cue = { speaker: 'mira' }) {
    if (!this.audioContext) return;
    if (this.audioContext.state === 'suspended') {
      this.audioContext.resume().catch(error => console.warn('[MiraB1Exam] AudioContext resume failed:', error));
    }
    const bytes = Uint8Array.from(atob(base64), c => c.charCodeAt(0));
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
    source.connect(this.ensurePlaybackBus() || this.audioContext.destination);

    const now = this.audioContext.currentTime;
    const startBuffer = 0.15;
    const safetyLead = 0.015;
    // Buffer the first chunk against network jitter, then resume promptly if
    // the queue underruns instead of adding another full buffer of silence.
    const at = this.nextAudioTime > now + safetyLead
      ? this.nextAudioTime
      : now + (this.nextAudioTime ? safetyLead : startBuffer);
    this.nextAudioTime = at + buffer.duration;
    source.cue = { ...cue, at };
    this.audioSources.add(source);
    source.onended = () => {
      this.audioSources.delete(source);
      source.disconnect();
      this.showSpeaker(this.heardCue());
      this.finishPlayback();
    };
    source.start(at);
    this.showSpeaker(this.heardCue());
  },

  // The earliest clip still queued: the one that is heard now.
  heardCue() {
    return [...this.audioSources].map(source => source.cue).filter(Boolean)
      .sort((a, b) => a.at - b.at)[0] || null;
  },

  ensurePlaybackBus() {
    if (!this.audioContext?.createGain) return null;
    if (this.playbackGain) return this.playbackGain;

    const gain = this.audioContext.createGain();
    // Keep final output gain identical to the Wiederholen playback path.
    gain.gain.value = 1.35;
    gain.connect(this.audioContext.destination);
    this.playbackGain = gain;
    this.playbackCompressor = null;
    return gain;
  },

  disconnectPlaybackBus() {
    for (const node of [this.playbackGain, this.playbackCompressor]) {
      try { node?.disconnect(); } catch (_) {}
    }
    this.playbackGain = null;
    this.playbackCompressor = null;
  },

  clearAudioPlayback() {
    this.outputDone = false;
    for (const s of this.audioSources) {
      s.onended = null;
      try { s.stop(); s.disconnect(); } catch (_) {}
    }
    this.audioSources.clear();
    this.nextAudioTime = 0;
    this.pcmCarry = null;
    this.showSpeaker(null);
  },

  interrupt() {
    this.clearAudioPlayback();
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ type: 'cancel', turn_id: this.currentTurnId }));
    }
    this.awaitingTurn = true;
    this.app.voice.setState('listening');
    this.examStatusLabel.textContent = 'Mira unterbrochen';
  },

  toggleMute() {
    this.isMuted = !this.isMuted;
    if (this.isMuted) this.interrupt();
    this.microphone?.getAudioTracks().forEach(t => { t.enabled = !this.isMuted; });
    this.btnMute.textContent = this.isMuted ? 'Mikrofon an' : 'Stummschalten';
    this.examStatusLabel.textContent = this.isMuted ? 'Mikrofon stummgeschaltet' : 'Mikrofon aktiv';
  },
};
