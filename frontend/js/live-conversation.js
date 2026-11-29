/* Live audio owns its microphone, output, cancellation, and connection lifecycle. */
import { getMicrophoneStream, populateMicrophoneSelect, preferredMicrophoneId } from './mic-helper.js';
import { installMethods } from './shared/methods.js';
import { MISSING_KEY_HINT } from './shared/account.js';
import { livekitCall } from './live-conversation/livekit.js';
import { socketCall } from './live-conversation/socket-call.js';
import { socketEvents } from './live-conversation/socket-events.js';
import { playback } from './live-conversation/playback.js';
import { realtimeCall } from './live-conversation/realtime.js';

// Chosen on the settings page: preferences of this browser.
const PROVIDER_KEY = 'mira_live_provider';
const PACE_KEY = 'mira_live_pace';

function storedChoice(key) {
  try {
    return globalThis.localStorage?.getItem(key) || null;
  } catch (error) {
    console.warn('[MiraLive] Saved settings cannot be read:', error);
    return null;
  }
}

/* Show the saved choice (if it still is one of the options) and save every change. */
function rememberChoice(select, key) {
  const saved = storedChoice(key);
  if (saved) {
    const fallback = select.value;
    select.value = saved;
    if (select.value !== saved) select.value = fallback;
  }
  select.addEventListener('change', () => {
    try {
      globalThis.localStorage?.setItem(key, select.value);
    } catch (error) {
      console.warn('[MiraLive] The setting could not be saved:', error);
    }
  });
}

export class MiraLiveConversation {
  constructor(app) {
    this.app = app;
    this.active = false;
    this.connecting = false;
    this.generation = 0;
    this.turnId = 0;
    this.sources = new Set();
    this.rows = new Map();
    this.preroll = [];
    this.muted = false;
    this.userSpeaking = false;
    this.speakingFrames = 0;
    this.silenceFrames = 0;
    this.noiseFloor = 0.003;
    this.outputDone = false;
    this.playbackGain = null;
    this.playbackCompressor = null;
    this.replyStartedAt = null;
    this.firstAudioMeasured = false;
    this.session = null;
    this.hasConnected = false;
    this.reconnecting = false;
    this.reconnectAttemptInFlight = false;
    this.reconnectAttempts = 0;
    this.livekitFallbackReason = null;
    this.livekitFallbackFreshConversation = false;
    this.livekitPlaybackBlocked = false;
    this.maxReconnectAttempts = 3;
    this.pingSequence = 0;
    this.lastPongSequence = 0;
    this.lastPongAt = 0;
    this.responseWatchdogTimer = null;
    this.button = document.getElementById('btn-live-start');
    this.muteButton = document.getElementById('btn-live-mute');
    this.interruptButton = document.getElementById('btn-live-interrupt');
    this.status = document.getElementById('live-status');
    this.detail = document.getElementById('live-detail');
    this.provider = document.getElementById('live-provider');
    this.pace = document.getElementById('live-pace');
    this.micSelect = document.getElementById('live-mic-select');
    if (this.micSelect) {
      populateMicrophoneSelect(this.micSelect);
    }
    rememberChoice(this.provider, PROVIDER_KEY);
    rememberChoice(this.pace, PACE_KEY);
    document.getElementById('btn-open-audio-settings')?.addEventListener('click', () => this.openAudioSettings());
    this.button.addEventListener('click', () => {
      if (this.active || this.connecting) this.stop();
      else this.start();
    });
    this.muteButton.addEventListener('click', () => this.setMuted(!this.muted));
    this.interruptButton.addEventListener('click', () => this.interrupt());
    window.addEventListener('pagehide', () => this.stop());
    this.loadAvailability();
  }

  async loadAvailability() {
    try {
      const response = await fetch('/api/mira/live/config');
      const config = await response.json();
      if (!response.ok) throw new Error(config.detail || 'Live voice is unavailable.');
      this.availability = config;
      if (config.preferred_provider && this.provider && !storedChoice(PROVIDER_KEY)) {
        this.provider.value = config.preferred_provider;
      }
      if (!config.configured) this.detail.textContent = config.message;
    } catch (error) {
      this.detail.textContent = error.message;
    }
  }

  openAudioSettings() {
    this.app.switchTab('settings');
    document.getElementById('audio-card')?.scrollIntoView?.({ block: 'start' });
    this.micSelect?.focus?.({ preventScroll: true });
  }

  // Opening the settings: microphones plugged in or named since the last look.
  refreshMicrophones() {
    return populateMicrophoneSelect(this.micSelect, null, preferredMicrophoneId());
  }

  setStatus(state, message) {
    this.status.textContent = message;
    document.getElementById('live-panel').dataset.state = state;
    const voiceState = { listening: 'listening', thinking: 'thinking', speaking: 'speaking' }[state];
    this.app.voice.setState(voiceState || 'idle');
    this.app.bausteine?.liveStatus(state);
  }

  // ``opener`` is the learner's first message, sent once the call is ready (topic starters).
  // ``brickGoals`` makes it a brick call (Bausteine tab): chunk ids Mira steers towards.
  async start({ opener = null, brickGoals = null } = {}) {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      this.detail.textContent = 'Microphone access requires localhost or HTTPS and a supported browser.';
      return;
    }
    if (this.app.hasOpenRouterKey && !this.app.hasOpenRouterKey()) {
      this.detail.textContent = MISSING_KEY_HINT;
      return;
    }
    this.app.exam?.stopExamIfRunning?.();
    this.opener = opener;
    this.brickGoals = brickGoals?.length ? [...brickGoals] : null;
    const generation = ++this.generation;
    this.connecting = true;
    this.hasConnected = false;
    this.reconnecting = false;
    this.reconnectAttemptInFlight = false;
    this.reconnectAttempts = 0;
    this.transport = this.provider.value;
    // Only Pipecat and LiveKit transcribe on the server, which a brick call needs.
    if (this.brickGoals && this.transport !== 'livekit') this.transport = 'pipecat';
    this.button.textContent = 'Abbrechen';
    this.provider.disabled = true;
    this.pace.disabled = true;
    document.getElementById('live-topic').disabled = true;
    document.getElementById('live-latency').textContent = '';
    this.app.speech.isLiveSession = true;
    this.app.speech.stopListening();
    this.app.speech.stopSpeaking();
    this.abort = new AbortController();
    this.rows.clear();
    this.setStatus('connecting', 'Verbindung wird aufgebaut…');
    document.body.classList.add('live-call-active');
    const startupTimeout = this.transport === 'livekit' ? 45000 : 30000;
    this.connectTimer = setTimeout(() => this.fail('Connection timed out. Please try again.'), startupTimeout);
    try {
      // Resume in the click gesture; visual presence never blocks audio startup.
      // Mira plays at the device's own rate, like the replay: a 16 kHz context cuts her voice
      // off at 8 kHz. Only the microphone is captured at the 16 kHz speech recognition uses.
      this.audioContext = new AudioContext({ latencyHint: 'interactive' });
      try {
        this.captureContext = new AudioContext({ sampleRate: 16000, latencyHint: 'interactive' });
      } catch (_) {
        this.captureContext = new AudioContext({ latencyHint: 'interactive' });
      }
      await Promise.all([this.audioContext.resume(), this.captureContext.resume()]);
      if (generation !== this.generation) return;

      const selectedMicId = this.micSelect?.value || null;
      this.setStatus('connecting', 'Mikrofon wird geöffnet…');
      const stream = await getMicrophoneStream(selectedMicId);
      void populateMicrophoneSelect(this.micSelect, null, stream.getAudioTracks?.()[0]?.getSettings?.().deviceId);
      if (generation !== this.generation) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      this.microphone = stream;
      stream.getTracks().forEach(track => {
        track.onended = () => { if (this.active) this.fail('Microphone disconnected. Reconnect it and start again.'); };
      });
      this.analyser = this.audioContext.createAnalyser();
      this.analyser.fftSize = 256;
      this.meter = new Float32Array(256);
      const scenario = this.brickGoals ? 'free_conversation' : this.app.activeTopicId();
      this.connectScenario = scenario;
      if (this.transport === 'livekit') {
        await this.connectLiveKit(scenario, generation);
      } else if (this.transport === 'gemini' || this.transport === 'openrouter' || this.transport === 'pipecat') {
        await this.connectLiveSocket(this.transport, scenario, generation);
      } else {
        await this.connectRealtime(scenario, generation);
      }
    } catch (error) {
      if (generation !== this.generation) return;
      this.fail(error.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Allow it in your browser, then start again.'
        : error.message);
    }
  }

  getRecentConversationHistory() {
    return [...this.rows.values()]
      .filter(row => (row.role === 'user' || row.role === 'teacher') && row.text?.trim())
      .slice(-20)
      .map(row => ({
        role: row.role === 'teacher' ? 'assistant' : 'user',
        content: row.text.trim().slice(0, 800),
      }));
  }

  armResponseWatchdog(timeoutMs, message) {
    clearTimeout(this.responseWatchdogTimer);
    const generation = this.generation;
    const socket = this.socket;
    this.responseWatchdogTimer = setTimeout(() => {
      this.responseWatchdogTimer = null;
      if (!this.active || generation !== this.generation) return;
      this.handlePipecatSocketFailure(generation, socket, message);
    }, timeoutMs);
  }

  send(event) {
    if (this.transport === 'livekit') {
      if (this.livekitRoom?.state === 'connected') {
        try {
          const payload = new TextEncoder().encode(JSON.stringify(event));
          this.livekitRoom.localParticipant.publishData(payload, { reliable: true });
        } catch (e) {
          console.warn('[MiraLiveKit] Failed to send data message:', e);
        }
      } else if (this.socket?.readyState === WebSocket.OPEN) {
        this.socket.send(JSON.stringify(event));
      }
      return;
    }
    const channel = (this.transport === 'gemini' || this.transport === 'openrouter' || this.transport === 'pipecat') ? this.socket : this.channel;
    if (channel?.readyState === 'open' || channel?.readyState === WebSocket.OPEN) {
      channel.send(JSON.stringify(event));
    }
  }

  interrupt(notify = true) {
    this.clearOutput();
    this.replyStartedAt = null;
    if (this.transport === 'pipecat' || this.transport === 'livekit') {
      this.awaitingPipecatTurn = true;
      this.send({ type: 'cancel' });
    } else if (this.transport === 'gemini' || this.transport === 'openrouter') {
      this.send({ type: 'cancel', turn_id: this.turnId });
      // Invalidate already queued events from the interrupted response.
      this.turnId += 1;
    } else {
      if (this.responseInProgress) this.send({ type: 'response.cancel' });
      this.send({ type: 'output_audio_buffer.clear' });
    }
    if (notify) this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Ich höre zu');
  }

  setMuted(muted) {
    this.muted = muted;
    this.microphone?.getAudioTracks().forEach(track => { track.enabled = !muted; });
    if (this.transport === 'livekit' && this.livekitRoom) {
      this.livekitRoom.localParticipant.setMicrophoneEnabled(!muted).catch(e => console.warn('[MiraLiveKit] Mute toggle error:', e));
    }
    this.userSpeaking = false;
    this.speakingFrames = 0;
    this.preroll = [];
    if (muted) this.interrupt(false);
    this.muteButton.setAttribute('aria-pressed', String(muted));
    this.muteButton.textContent = muted ? 'Mikrofon an' : 'Stummschalten';
    this.setStatus('listening', muted ? 'Mikrofon stumm' : 'Mira hört zu');
  }

  sendText(text) {
    if (!this.active) return false;
    this.interrupt(false);
    this.userSpeaking = false;
    this.speakingFrames = 0;
    this.preroll = [];
    if (this.transport !== 'pipecat' && this.transport !== 'livekit') this.turnId += 1;
    this.replyStartedAt = performance.now();
    this.firstAudioMeasured = false;
    if (this.transport !== 'pipecat' && this.transport !== 'livekit') this.updateTranscript(`user-${this.turnId}`, 'user', text, true);
    if (this.transport === 'gemini' || this.transport === 'openrouter' || this.transport === 'pipecat' || this.transport === 'livekit') this.send({ type: 'text', text, turn_id: this.turnId });
    else {
      this.send({ type: 'conversation.item.create', item: { type: 'message', role: 'user', content: [{ type: 'input_text', text }] } });
      this.send({ type: 'response.create' });
    }
    this.setStatus('thinking', 'Mira antwortet…');
    return true;
  }

  fail(message) {
    this.stop();
    this.setStatus('error', 'Verbindung unterbrochen');
    this.detail.textContent = message;
  }

  stop() {
    ++this.generation;
    this.active = false;
    this.connecting = false;
    this.abort?.abort();
    for (const timer of ['connectTimer', 'socketReadyTimer', 'disconnectTimer', 'sessionTimer', 'meterTimer', 'pingTimer', 'reconnectTimer', 'reconnectResetTimer', 'responseWatchdogTimer']) {
      clearTimeout(this[timer]);
      clearInterval(this[timer]);
      this[timer] = null; // ready() only starts the meter and session backstop when unset
    }
    this.clearOutput();
    this.capture?.disconnect();
    this.micSource?.disconnect();
    this.remoteSource?.disconnect();
    this.microphone?.getTracks().forEach(track => { track.onended = null; track.stop(); });
    this.socket?.close();
    this.channel?.close();
    this.pc?.close();
    if (this.livekitRoom) {
      try { this.livekitRoom.disconnect(); } catch (_) {}
      this.livekitRoom = null;
    }
    if (this.remoteAudioElement) {
      try { this.remoteAudioElement.remove(); } catch (_) {}
      this.remoteAudioElement = null;
    }
    this.disconnectOutputChain();
    this.audioContext?.close().catch(() => {});
    this.captureContext?.close().catch(() => {});
    this.microphone = null;
    this.capture = null;
    this.micSource = null;
    this.remoteSource = null;
    this.analyser = null;
    this.audioContext = null;
    this.captureContext = null;
    this.socket = null;
    this.channel = null;
    this.pc = null;
    this.preroll = [];
    this.userSpeaking = false;
    this.speakingFrames = 0;
    this.muted = false;
    this.replyStartedAt = null;
    this.hasConnected = false;
    this.livekitFallbackFreshConversation = false;
    this.livekitFallbackReason = null;
    this.livekitPlaybackBlocked = false;
    this.reconnecting = false;
    this.reconnectAttemptInFlight = false;
    this.reconnectAttempts = 0;
    this.idleWarningShown = false;
    this.opener = null;
    this.brickGoals = null;
    this.app.speech.isLiveSession = false;
    this.button.textContent = 'Gespräch starten';
    this.muteButton.disabled = true;
    this.muteButton.textContent = 'Stummschalten';
    this.muteButton.setAttribute('aria-pressed', 'false');
    this.interruptButton.disabled = true;
    this.provider.disabled = false;
    this.pace.disabled = false;
    document.getElementById('live-topic').disabled = false;
    document.getElementById('live-mic-level').style.setProperty('--level', 0);
    document.body.classList.remove('live-call-active');
    this.setStatus('idle', 'Bereit für ein Gespräch');
    this.detail.textContent = 'Dein Mikrofon ist aus. Starte, wenn du bereit bist.';
    this.app.bausteine?.liveStopped();
  }
}

installMethods(MiraLiveConversation, livekitCall, socketCall, socketEvents, playback, realtimeCall);
