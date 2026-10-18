/** Lightweight audio playback and state indicator for Mira's voice. */
export class MiraVoicePresence {
  constructor() {
    this.audioContext = null;
    this.outputGain = null;
    this.outputAnalyser = null;
    this.levelSamples = null;
    this.meterFrame = null;
    this.currentSource = null;
    this.speechEndCallback = null;
    this.currentState = 'idle';
    this.currentMood = 'neutral';
    this.isLoaded = false;
    this.lastSpokenText = '';
    this.replayButton = document.getElementById('btn-replay-speech');
    this.stopButton = document.getElementById('btn-stop-speech');
    if (this.replayButton) this.replayButton.disabled = true;
    if (this.stopButton) this.stopButton.disabled = true;
    this.subtitlesText = document.getElementById('subtitles-text');
    this.statusText = document.getElementById('voice-status-text');
    this.orbs = [...document.querySelectorAll('.voice-presence')];
  }

  async init() {
    this.orbs = [...document.querySelectorAll('.voice-presence')];
    this.setIdle();
    this.isLoaded = true;
  }

  async resumeAudio() {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return null;
    if (!this.audioContext || this.audioContext.state === 'closed') {
      this.audioContext = new AudioContextClass({ latencyHint: 'interactive' });
    }
    if (this.audioContext.state === 'suspended') await this.audioContext.resume();
    if (!this.outputGain) {
      this.outputGain = this.audioContext.createGain();
      this.outputGain.gain.value = 1.35;
      this.outputAnalyser = this.audioContext.createAnalyser();
      this.outputAnalyser.fftSize = 128;
      this.levelSamples = new Float32Array(this.outputAnalyser.fftSize);
      this.outputGain.connect(this.outputAnalyser);
      this.outputAnalyser.connect(this.audioContext.destination);
    }
    return this.audioContext;
  }

  setState(state) {
    this.currentState = state;
    if (this.stopButton) this.stopButton.disabled = state !== 'speaking';
    const labels = {
      idle: 'Bereit',
      listening: 'Mira hört zu',
      thinking: 'Mira denkt nach',
      speaking: 'Mira spricht'
    };
    if (this.statusText) this.statusText.textContent = labels[state] || state;
    this.orbs.forEach(orb => {
      orb.dataset.state = state;
      orb.setAttribute('aria-label', labels[state] || state);
    });
    if (state !== 'speaking') this.setLiveAudioLevel(0);
  }

  setIdle() { this.setState('idle'); }
  setListening() { this.setState('listening'); }
  setThinking() { this.setState('thinking'); }
  setSpeaking() { this.setState('speaking'); }

  setMood(mood) {
    this.currentMood = mood;
    this.orbs.forEach(orb => { orb.dataset.mood = mood; });
  }

  setLiveAudioLevel(rms) {
    const normalized = Math.min(1, Math.max(0, Number(rms || 0) * 7));
    const scale = (1 + normalized * 0.22).toFixed(3);
    this.orbs.forEach(orb => orb.style.setProperty('--voice-scale', scale));
  }

  speak(text) {
    if (!text) return;
    this.lastSpokenText = text;
    this.setReplayAvailable(true);
    if (this.subtitlesText) this.subtitlesText.textContent = text;
    this.setSpeaking();
  }

  async speakWithAudio(audioBuffer, text, onComplete = null) {
    if (!audioBuffer) return;
    this.stop();
    const context = await this.resumeAudio();
    if (!context || context.state !== 'running') throw new Error('Mira audio output is unavailable.');

    this.lastSpokenText = text;
    this.setReplayAvailable(true);
    this.speechEndCallback = onComplete;
    if (this.subtitlesText) this.subtitlesText.textContent = text;
    this.setSpeaking();

    const source = context.createBufferSource();
    source.buffer = audioBuffer;
    source.connect(this.outputGain);
    this.currentSource = source;
    source.onended = () => {
      if (this.currentSource !== source) return;
      this.currentSource = null;
      source.disconnect();
      cancelAnimationFrame(this.meterFrame);
      this.meterFrame = null;
      this.setLiveAudioLevel(0);
      this.setIdle();
      const callback = this.speechEndCallback;
      this.speechEndCallback = null;
      if (typeof callback === 'function') callback();
    };
    source.start();
    this.measurePlayback();
  }

  setReplayAvailable(available) {
    if (this.replayButton) this.replayButton.disabled = !available;
  }

  measurePlayback() {
    if (!this.currentSource || !this.outputAnalyser || !this.levelSamples) return;
    this.outputAnalyser.getFloatTimeDomainData(this.levelSamples);
    const sum = this.levelSamples.reduce((total, sample) => total + sample * sample, 0);
    this.setLiveAudioLevel(Math.sqrt(sum / this.levelSamples.length));
    this.meterFrame = requestAnimationFrame(() => this.measurePlayback());
  }

  stop() {
    cancelAnimationFrame(this.meterFrame);
    this.meterFrame = null;
    const source = this.currentSource;
    this.currentSource = null;
    if (source) {
      source.onended = null;
      try { source.stop(); } catch (_) { /* already ended */ }
      try { source.disconnect(); } catch (_) { /* already disconnected */ }
    }
    this.speechEndCallback = null;
    this.setLiveAudioLevel(0);
    this.setIdle();
  }
}
