/* Live audio owns its microphone, output, cancellation, and connection lifecycle. */
import { getMicrophoneStream, populateMicrophoneSelect } from './mic-helper.js';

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
      if (config.preferred_provider && this.provider) {
        this.provider.value = config.preferred_provider;
      }
      if (!config.configured) this.detail.textContent = config.message;
    } catch (error) {
      this.detail.textContent = error.message;
    }
  }

  setStatus(state, message) {
    this.status.textContent = message;
    document.getElementById('live-panel').dataset.state = state;
    const voiceState = { listening: 'listening', thinking: 'thinking', speaking: 'speaking' }[state];
    this.app.voice.setState(voiceState || 'idle');
  }

  async start() {
    if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
      this.detail.textContent = 'Microphone access requires localhost or HTTPS and a supported browser.';
      return;
    }
    this.app.exam?.stopExamIfRunning?.();
    const generation = ++this.generation;
    this.connecting = true;
    this.hasConnected = false;
    this.reconnecting = false;
    this.reconnectAttemptInFlight = false;
    this.reconnectAttempts = 0;
    this.transport = this.provider.value;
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
      try {
        this.audioContext = new AudioContext({ sampleRate: 16000, latencyHint: 'interactive' });
      } catch (_) {
        this.audioContext = new AudioContext({ latencyHint: 'interactive' });
      }
      await this.audioContext.resume();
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
      const scenario = document.getElementById('live-topic').value === 'current'
        ? this.app.currentScenarioId : 'free_conversation';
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

  async connectLiveKit(scenario, generation) {
    const voiceSettings = this.app.speech.calculateTtsParams();
    const startPayload = {
      scenario,
      pace: this.pace.value,
      tts_voice: this.app.speech.neuralVoice,
      tts_rate: voiceSettings.rateParam,
      tts_volume: voiceSettings.volumeParam,
      tts_pitch: voiceSettings.pitchParam,
      initial_turn_id: this.turnId,
      conversation_id: this.app.currentConversationId || undefined,
      teaching_mode: this.app.correctionMode === 'guided_practice' ? 'teacher' : 'partner',
      resume_session: this.hasConnected || Boolean(this.app.currentConversationId),
      conversation_history: this.hasConnected ? this.getRecentConversationHistory() : [],
    };

    let data;
    this.setStatus('connecting', 'LiveKit-Sitzung wird vorbereitet…');
    try {
      const response = await fetch('/api/mira/live/livekit/token', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: this.abort?.signal,
        body: JSON.stringify(startPayload),
      });

      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: 'LiveKit Verbindung fehlgeschlagen.' }));
        throw new Error(err.detail || 'LiveKit konnte nicht gestartet werden.');
      }
      data = await response.json();
    } catch (tokenErr) {
      if (generation !== this.generation) return;
      console.warn('[MiraLive] LiveKit token request failed, trying socket fallback:', tokenErr);
      this.livekitFallbackReason = `LiveKit konnte nicht gestartet werden (${tokenErr.message}). Mira nutzt vorübergehend die Pipecat-Verbindung.`;
      this.setStatus('connecting', 'LiveKit nicht erreichbar · wechsle zu Pipecat…');
      await this.connectLiveSocket('livekit', scenario, generation);
      return;
    }

    const { url, token, conversation_id } = data;
    if (generation !== this.generation) return;
    this.livekitFallbackFreshConversation = Boolean(
      conversation_id && Number(conversation_id) !== Number(startPayload.conversation_id),
    );
    if (conversation_id) {
      this.app.currentConversationId = conversation_id;
      void this.app.refreshMiraHistory?.();
    }

    const LK = window.LivekitClient;
    if (!LK) {
      console.warn('[MiraLive] LiveKit client SDK not loaded, using livekit websocket route...');
      this.livekitFallbackReason = 'Das LiveKit-Browsermodul ist nicht geladen. Mira nutzt vorübergehend die Pipecat-Verbindung.';
      this.setStatus('connecting', 'LiveKit-Modul fehlt · wechsle zu Pipecat…');
      await this.connectLiveSocket('livekit', scenario, generation);
      return;
    }

    const room = new LK.Room({
      adaptiveStream: true,
      dynacast: true,
      singlePeerConnection: false,
    });
    this.livekitRoom = room;
    let intentionalDisconnect = false;

    room.on(LK.RoomEvent.Connected, () => {
      if (generation !== this.generation) return;
      this.setStatus('connecting', 'LiveKit-Raum verbunden · Mikrofon wird veröffentlicht…');
    });

    room.on(LK.RoomEvent.ConnectionStateChanged, state => {
      if (generation !== this.generation || intentionalDisconnect) return;
      if (state === 'reconnecting') {
        this.setStatus('connecting', 'LiveKit-Verbindung wird wiederhergestellt…');
      }
    });

    room.on(LK.RoomEvent.TrackSubscribed, (track, publication, participant) => {
      if (generation !== this.generation) return;
      if (track.kind === LK.Track.Kind.Audio) {
        const audioElement = track.attach();
        audioElement.autoplay = true;
        audioElement.playsInline = true;
        audioElement.volume = 1;
        audioElement.style.display = 'none';
        document.body.appendChild(audioElement);
        this.remoteAudioElement = audioElement;
        const playback = audioElement.play?.();
        if (playback?.catch) {
          void playback.catch(error => {
            if (generation !== this.generation) return;
            this.livekitPlaybackBlocked = true;
            this.detail.textContent = 'Mikrofon verbunden, aber der Browser blockiert die Audioausgabe. Prüfe die Tonfreigabe für Mira.';
            console.warn('[MiraLiveKit] Browser blocked remote audio playback:', error);
          });
        }

        try {
          if (this.audioContext && this.analyser && track.mediaStreamTrack) {
            const stream = new MediaStream([track.mediaStreamTrack]);
            this.remoteSource = this.audioContext.createMediaStreamSource(stream);
            this.remoteSource.connect(this.analyser);
          }
        } catch (e) {
          console.warn('[MiraLiveKit] Analyser routing warning:', e);
        }
      }
    });

    room.on(LK.RoomEvent.TrackUnsubscribed, track => {
      for (const element of track.detach?.() || []) element.remove();
      if (track.kind === LK.Track.Kind.Audio) this.remoteAudioElement = null;
    });

    room.on(LK.RoomEvent.DataReceived, (payload, participant, kind, topic) => {
      if (generation !== this.generation) return;
      try {
        const text = new TextDecoder().decode(payload);
        const event = JSON.parse(text);
        this.handleOpenRouterEvent(event);
      } catch (err) {
        console.warn('[MiraLiveKit] Data packet decode error:', err);
      }
    });

    room.on(LK.RoomEvent.Disconnected, () => {
      if (intentionalDisconnect || generation !== this.generation || (!this.active && !this.connecting)) return;
      if (!this.hasConnected) {
        this.fail('LiveKit Verbindung wurde getrennt.');
        return;
      }

      this.livekitRoom = null;
      this.livekitFallbackReason = 'LiveKit wurde unterbrochen. Mira setzt das Gespräch über Pipecat fort.';
      this.setStatus('connecting', 'LiveKit getrennt · Mira verbindet sich erneut…');
      console.warn('[MiraLiveKit] Room disconnected during the call; resuming through Pipecat.');
      this.connectLiveSocket('livekit', scenario, generation).catch(error => {
        if (generation === this.generation) this.fail(error.message || 'Pipecat Wiederverbindung fehlgeschlagen.');
      });
    });

    try {
      this.setStatus('connecting', 'LiveKit verbindet sich; verfügbare Regionen werden geprüft…');
      const connectPromise = room.connect(url, token, { autoSubscribe: true });
      let connectTimeout;
      try {
        await Promise.race([
          connectPromise,
          new Promise((_, reject) => {
            connectTimeout = setTimeout(() => reject(new Error('LiveKit WebRTC connection timed out')), 20000);
          }),
        ]);
      } finally {
        clearTimeout(connectTimeout);
      }

      if (generation !== this.generation) {
        intentionalDisconnect = true;
        await room.disconnect();
        return;
      }

      this.setStatus('connecting', 'Mikrofon wird mit LiveKit verbunden…');
      const audioTrack = this.microphone?.getAudioTracks?.()[0];
      if (!audioTrack) throw new Error('Kein Mikrofon-Audiosignal verfügbar.');
      try {
        await room.localParticipant.publishTrack(audioTrack, {
          name: 'microphone',
          source: LK.Track?.Source?.Microphone || 'microphone',
        });
        if (this.muted) audioTrack.enabled = false;
      } catch (trackErr) {
        console.warn('[MiraLiveKit] Direct track publish failed, using setMicrophoneEnabled:', trackErr);
        const selectedMicId = this.micSelect?.value || undefined;
        await room.localParticipant.setMicrophoneEnabled(!this.muted, { deviceId: selectedMicId });
      }

      await this.waitForLiveKitAgent(data.session_id, generation);
      if (generation === this.generation) this.ready();
    } catch (webrtcErr) {
      if (generation !== this.generation) return;
      console.warn('[MiraLiveKit] LiveKit WebRTC connect error/timeout:', webrtcErr.message);
      intentionalDisconnect = true;
      try { await room.disconnect(); } catch (_) {}
      this.livekitRoom = null;
      this.livekitFallbackReason = `LiveKit konnte nicht vollständig verbinden (${webrtcErr.message}). Mira nutzt vorübergehend die Pipecat-Verbindung.`;
      console.info('[MiraLiveKit] Falling back to Pipecat WebSocket route...');
      this.setStatus('connecting', 'LiveKit nicht bereit · wechsle zu Pipecat…');
      await this.connectLiveSocket('livekit', scenario, generation);
      return;
    }
  }

  async waitForLiveKitAgent(sessionId, generation) {
    if (!sessionId) throw new Error('LiveKit hat keine Sitzungskennung zurückgegeben.');
    const deadline = Date.now() + 15000;
    while (Date.now() < deadline) {
      if (generation !== this.generation) return;
      const response = await fetch(`/api/mira/live/livekit/session/${encodeURIComponent(sessionId)}`, {
        signal: this.abort?.signal,
      });
      const state = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(state.detail || 'Miras LiveKit-Status konnte nicht gelesen werden.');
      if (state.status === 'connected') return;
      if (state.status === 'failed' || state.status === 'ended') {
        throw new Error(state.message || 'Miras LiveKit-Verbindung wurde beendet.');
      }
      await new Promise(resolve => setTimeout(resolve, 500));
    }
    throw new Error('Mira ist dem LiveKit-Raum nicht rechtzeitig beigetreten.');
  }

  async connectOpenRouter(scenario, generation) {
    return this.connectLiveSocket('openrouter', scenario, generation);
  }

  async connectLiveSocket(endpoint, scenario, generation) {
    if (endpoint === 'pipecat' || endpoint === 'livekit') clearTimeout(this.connectTimer);
    if (!this.capture) {
      await this.audioContext.audioWorklet.addModule('/js/live-capture-worklet.js');
      if (generation !== this.generation) return;
      this.connectOutputChain();
      this.capture = new AudioWorkletNode(this.audioContext, 'mira-capture');
      this.capture.port.onmessage = event => {
        if (generation === this.generation && this.active && (!this.muted || this.transport === 'pipecat' || this.transport === 'livekit')) this.captureFrame(event.data);
      };
      this.micSource = this.audioContext.createMediaStreamSource(this.microphone);
      this.micSource.connect(this.capture);
      // Worklet output is silent; connecting it keeps capture running across browsers.
      this.capture.connect(this.audioContext.destination);
    }
    if (generation !== this.generation) return;
    const socket = new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/api/mira/live/${endpoint}`);
    this.socket = socket;
    clearTimeout(this.socketReadyTimer);
    this.socketReadyTimer = setTimeout(() => {
      if (generation !== this.generation || socket !== this.socket) return;
      if (endpoint === 'pipecat' || endpoint === 'livekit') this.handlePipecatSocketFailure(generation, socket, 'Mira hat nicht rechtzeitig geantwortet.');
      else this.fail('Live voice did not become ready. Please try again.');
    }, 12000);
    socket.onopen = () => {
      if (generation !== this.generation || socket !== this.socket) return;
      const startMessage = { scenario, sample_rate: this.audioContext.sampleRate, pace: this.pace.value };
      if (endpoint === 'pipecat' || endpoint === 'livekit') {
        const voiceSettings = this.app.speech.calculateTtsParams();
        startMessage.tts_voice = this.app.speech.neuralVoice;
        startMessage.tts_rate = voiceSettings.rateParam;
        startMessage.tts_volume = voiceSettings.volumeParam;
        startMessage.tts_pitch = voiceSettings.pitchParam;
        startMessage.initial_turn_id = this.turnId;
        startMessage.conversation_id = this.app.currentConversationId || undefined;
        startMessage.teaching_mode = this.app.correctionMode === 'guided_practice' ? 'teacher' : 'partner';
        startMessage.resume_session = this.hasConnected || (
          Boolean(this.app.currentConversationId) && !this.livekitFallbackFreshConversation
        );
        if (this.hasConnected) startMessage.conversation_history = this.getRecentConversationHistory();
      }
      socket.send(JSON.stringify(startMessage));
    };
    socket.onmessage = (event) => {
      if (generation !== this.generation || socket !== this.socket) return;
      try { this.handleOpenRouterEvent(JSON.parse(event.data)); }
      catch (_) { this.fail('Invalid live audio response. Please reconnect.'); }
    };
    socket.onclose = () => {
      if (generation === this.generation && socket === this.socket) {
        if (this.connecting && this.transport === 'gemini') {
          console.warn('[MiraLive] Gemini connection closed before ready, falling back to OpenRouter...');
          this.transport = 'openrouter';
          if (this.provider) this.provider.value = 'openrouter';
          this.setStatus('connecting', 'Wechsle automatisch zu OpenRouter Audio…');
          this.connectLiveSocket('openrouter', scenario, generation);
          return;
        }
        if (endpoint === 'pipecat' || endpoint === 'livekit') {
          this.handlePipecatSocketFailure(generation, socket, 'Die Verbindung wurde kurz unterbrochen.');
          return;
        }
        this.fail('Call disconnected. Start again to reconnect.');
      }
    };
    socket.onerror = () => {
      if (generation === this.generation && socket === this.socket) {
        if (this.connecting && this.transport === 'gemini') {
          console.warn('[MiraLive] Gemini connection error, falling back to OpenRouter...');
          this.transport = 'openrouter';
          if (this.provider) this.provider.value = 'openrouter';
          this.setStatus('connecting', 'Wechsle automatisch zu OpenRouter Audio…');
          this.connectLiveSocket('openrouter', scenario, generation);
          return;
        }
        if (endpoint === 'pipecat' || endpoint === 'livekit') {
          this.handlePipecatSocketFailure(generation, socket, 'Die Verbindung wurde kurz unterbrochen.');
          try { socket.close(); } catch (_) { /* socket is already closed */ }
          return;
        }
        this.fail('Could not connect to live voice. Check the server.');
      }
    };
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

  handlePipecatSocketFailure(generation, socket, message) {
    if (generation !== this.generation || (socket && socket !== this.socket)) return;
    if (!this.active && !this.connecting) return;
    if (socket) {
      this.socket = null;
      try { socket.close(); } catch (_) { /* socket is already closed */ }
    }
    clearTimeout(this.socketReadyTimer);
    clearTimeout(this.responseWatchdogTimer);
    this.responseWatchdogTimer = null;
    clearInterval(this.pingTimer);
    this.reconnectAttemptInFlight = false;
    this.clearOutput();
    if (!this.reconnecting) {
      this.reconnecting = true;
      this.connecting = true;
      this.microphone?.getAudioTracks().forEach(track => { track.enabled = false; });
      this.detail.textContent = 'Ich stelle das Gespräch wieder her. Falls du gerade gesprochen hast, wiederhole bitte den letzten Satz.';
    }
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      this.fail(`${message} Automatische Wiederherstellung nach ${this.maxReconnectAttempts} Versuchen fehlgeschlagen. Bitte starte das Gespräch erneut.`);
      return;
    }
    const attempt = ++this.reconnectAttempts;
    const delays = [450, 1100, 2200];
    this.button.textContent = this.active ? 'Gespräch beenden' : 'Abbrechen';
    this.setStatus('connecting', `Verbindung wird wiederhergestellt · Versuch ${attempt} von ${this.maxReconnectAttempts}…`);
    clearTimeout(this.reconnectTimer);
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      if (generation !== this.generation) return;
      this.reconnectAttemptInFlight = true;
      this.connectLiveSocket(this.transport === 'livekit' ? 'livekit' : 'pipecat', this.connectScenario, generation).catch(error => {
        this.reconnectAttemptInFlight = false;
        this.handlePipecatSocketFailure(generation, null, error.message || message);
      });
    }, delays[attempt - 1]);
  }

  ready() {
    const resumed = this.hasConnected;
    clearTimeout(this.connectTimer);
    clearTimeout(this.socketReadyTimer);
    clearTimeout(this.reconnectTimer);
    clearInterval(this.pingTimer);
    clearTimeout(this.responseWatchdogTimer);
    this.responseWatchdogTimer = null;
    this.reconnectTimer = null;
    this.reconnectAttemptInFlight = false;
    this.reconnecting = false;
    this.connecting = false;
    if (!resumed) {
      this.turnId = 0;
      this.awaitingPipecatTurn = false;
    }
    this.hasConnected = true;
    this.livekitFallbackFreshConversation = false;
    this.connecting = false;
    this.active = true;
    this.button.textContent = 'Gespräch beenden';
    this.muteButton.disabled = false;
    this.interruptButton.disabled = false;
    this.detail.textContent = this.livekitFallbackReason
      || (this.livekitPlaybackBlocked
        ? 'Mikrofon verbunden, aber die Audioausgabe ist blockiert. Prüfe die Tonfreigabe für Mira.'
        : resumed
          ? 'Verbindung wiederhergestellt. Sprich einfach weiter; deinen bisherigen Gesprächsverlauf habe ich behalten.'
          : 'Sprich einfach los. Du kannst Mira jederzeit unterbrechen.');
    this.microphone?.getAudioTracks().forEach(track => { track.enabled = !this.muted; });
    this.setStatus('listening', 'Mira hört zu');
    if (!this.meterTimer) this.meterTimer = setInterval(() => this.measureOutput(), 40);
    if (this.transport === 'pipecat' || (this.transport === 'livekit' && !this.livekitRoom)) {
      this.lastPongAt = Date.now();
      this.lastPongSequence = this.pingSequence;
      this.pingTimer = setInterval(() => {
        const socket = this.socket;
        if (!this.active || socket?.readyState !== WebSocket.OPEN) return;
        if (Date.now() - this.lastPongAt > 45000) {
          this.handlePipecatSocketFailure(this.generation, socket, 'Die Verbindung antwortet nicht mehr.');
          return;
        }
        const pingId = ++this.pingSequence;
        try { socket.send(JSON.stringify({ type: 'ping', ping_id: pingId })); }
        catch (_) { this.handlePipecatSocketFailure(this.generation, socket, 'Die Verbindung wurde kurz unterbrochen.'); }
      }, 15000);
      clearTimeout(this.reconnectResetTimer);
      this.reconnectResetTimer = setTimeout(() => {
        if (this.active && !this.reconnecting) this.reconnectAttempts = 0;
      }, 60000);
    } else {
      this.pingTimer = setInterval(() => this.send({ type: 'ping' }), 30000);
    }
    // Explicit end plus a bounded session prevent an abandoned open microphone.
    if (!this.sessionTimer) {
      this.sessionTimer = setTimeout(() => {
        this.stop();
        this.detail.textContent = 'Die 30-minütige Sitzung ist beendet. Starte ein neues Gespräch.';
      }, 30 * 60 * 1000);
    }
  }

  captureFrame({ pcm, rms }) {
    document.getElementById('live-mic-level')?.style.setProperty('--level', Math.min(1, rms * 12));
    if (this.transport === 'livekit' && this.livekitRoom) return;
    if (this.socket?.readyState !== WebSocket.OPEN) return;
    if (this.transport === 'pipecat' || this.transport === 'livekit') {
      if (this.socket.bufferedAmount > 512000) {
        this.fail('Die Audioverbindung ist überlastet. Bitte neu verbinden.');
        return;
      }
      this.socket.send(this.muted ? new ArrayBuffer(pcm.byteLength) : pcm);
      return; // Server VAD owns speech detection
    }
    const threshold = Math.max(0.013, this.noiseFloor * 3);
    const voiced = rms > threshold;
    if (!this.userSpeaking) {
      if (!voiced) this.noiseFloor = this.noiseFloor * 0.97 + Math.min(rms, 0.012) * 0.03;
      this.preroll.push(pcm);
      if (this.preroll.length > 15) this.preroll.shift();
      this.speakingFrames = voiced ? this.speakingFrames + 1 : 0;
      if (this.speakingFrames < 6) return;
      this.interrupt(false);
      this.userSpeaking = true;
      this.silenceFrames = 0;
      this.turnFrames = 0;
      this.turnId += 1;
      this.send({ type: 'speech_start', turn_id: this.turnId });
      for (const frame of this.preroll) this.socket.send(frame);
      this.preroll = [];
      this.setStatus('listening', 'Ich höre dir zu…');
      return;
    }
    if (this.socket.bufferedAmount > 512000) {
      this.fail('The connection cannot keep up with microphone audio. Please reconnect.');
      return;
    }
    this.socket.send(pcm);
    this.turnFrames += 1;
    this.silenceFrames = voiced ? 0 : this.silenceFrames + 1;
    const silenceMs = { quick: 300, balanced: 450, patient: 850 }[this.pace.value];
    if (this.silenceFrames * 20 >= silenceMs || this.turnFrames >= 1900) {
      this.userSpeaking = false;
      this.speakingFrames = 0;
      // Includes the locally observed end-of-speech pause in the displayed latency.
      this.replyStartedAt = performance.now() - this.silenceFrames * 20;
      this.firstAudioMeasured = false;
      this.send({ type: 'commit', turn_id: this.turnId });
      this.updateTranscript(`user-${this.turnId}`, 'user', 'Gesprochene Nachricht', true);
      this.setStatus('thinking', 'Mira antwortet…');
    }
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

  handleOpenRouterEvent(event) {
    if (event.type === 'conversation_started') {
      this.app.currentConversationId = event.conversation_id || this.app.currentConversationId;
      void this.app.refreshMiraHistory?.();
      return;
    }
    if (event.type === 'ready') {
      this.ready();
      return;
    }
    if (event.type === 'pong') {
      const pingId = Number(event.ping_id);
      if (
        this.transport === 'pipecat' && Number.isInteger(pingId)
        && pingId > this.lastPongSequence && pingId <= this.pingSequence
      ) {
        this.lastPongSequence = pingId;
        this.lastPongAt = Date.now();
      }
      return;
    }
    if (event.type === 'provider_error' && this.transport === 'pipecat') {
      this.handlePipecatSocketFailure(
        this.generation,
        this.socket,
        event.message || 'Die Sprachausgabe wurde unterbrochen. Verbindung wird wiederhergestellt.'
      );
      return;
    }
    if (this.transport === 'pipecat' || this.transport === 'livekit') {
      if (['user_speech_start', 'user_text_start', 'turn_cancelled'].includes(event.type)) {
        if (event.turn_id < this.turnId) return;
        this.turnId = event.turn_id;
        clearTimeout(this.responseWatchdogTimer);
        this.responseWatchdogTimer = null;
        this.clearOutput();
        this.awaitingPipecatTurn = false;
        this.userSpeaking = event.type === 'user_speech_start';
        if (event.type === 'user_text_start' && event.text) {
          this.updateTranscript(`user-${event.turn_id}`, 'user', event.text, true);
          const requestedMode = this.app.parseConversationModeCommand?.(event.text);
          if (requestedMode) this.app.setCorrectionMode(requestedMode);
        }
        this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Ich höre dir zu…');
        return;
      }
      if (event.type === 'user_speech_stop') {
        if (event.turn_id !== this.turnId) return;
        this.userSpeaking = false;
        if (event.response_expected === false || (!event.text?.trim() && !event.transcription_uncertain)) {
          clearTimeout(this.responseWatchdogTimer);
          this.responseWatchdogTimer = null;
          this.setStatus('listening', 'Nicht verstanden · Bitte sprich noch einmal');
          return;
        }
        this.replyStartedAt = performance.now();
        this.firstAudioMeasured = false;
        if (event.transcription_uncertain) {
          this.detail.textContent = 'Mira hat dich akustisch nicht sicher verstanden. Dieser Satz wird nicht bewertet; sie bittet dich um eine Wiederholung.';
        }
        if (event.text) {
          this.updateTranscript(`user-${event.turn_id}`, 'user', event.text, true);
          const requestedMode = this.app.parseConversationModeCommand?.(event.text);
          if (requestedMode) this.app.setCorrectionMode(requestedMode);
        }
        this.setStatus('thinking', 'Mira antwortet…');
        this.armResponseWatchdog(
          45000,
          'Mira antwortet nicht. Die Sprachverbindung wird wiederhergestellt.'
        );
        return;
      }
      if (this.awaitingPipecatTurn && event.turn_id != null) return;
    }
    if (event.turn_id != null && event.turn_id !== this.turnId) return;
    if (event.type === 'error') {
      if (this.transport === 'pipecat' || this.transport === 'livekit') { this.fail(event.message); return; }
      if (this.connecting) {
        if (this.transport === 'gemini') {
          console.warn('[MiraLive] Gemini connection error, falling back to OpenRouter:', event.message);
          this.transport = 'openrouter';
          if (this.provider) this.provider.value = 'openrouter';
          this.setStatus('connecting', 'Wechsle automatisch zu OpenRouter Audio…');
          const scenario = document.getElementById('live-topic')?.value === 'current'
            ? this.app.currentScenarioId : 'free_conversation';
          this.connectLiveSocket('openrouter', scenario, this.generation);
          return;
        }
        this.fail(event.message);
      } else {
        this.clearOutput();
        this.detail.textContent = event.message;
        this.setStatus('listening', 'Versuche es noch einmal');
      }
    } else if (event.type === 'response_start') {
      this.outputDone = false;
      this.nextAudioTime = this.audioContext.currentTime + 0.06;
      if (this.transport === 'pipecat' || this.transport === 'livekit') {
        this.armResponseWatchdog(
          25000,
          'Mira hat keine Sprachausgabe gesendet. Die Verbindung wird wiederhergestellt.'
        );
      }
    } else if (event.type === 'audio') {
      if (this.transport === 'pipecat' || this.transport === 'livekit') {
        this.armResponseWatchdog(
          25000,
          'Miras Sprachausgabe ist stecken geblieben. Die Verbindung wird wiederhergestellt.'
        );
      }
      this.playPCM(event.data);
    } else if (event.type === 'transcript') {
      this.updateTranscript(`assistant-${event.turn_id}`, 'teacher', event.delta);
    } else if (event.type === 'board_action') {
      console.log('[MiraLive] Received synchronized teacher board action:', event.action);
      if (window.miraWhiteboard) {
        window.miraWhiteboard.handleTeacherActions([event.action]);
      }
      const btnTafel = document.getElementById('btn-toggle-live-tafel');
      if (btnTafel) {
        btnTafel.classList.add('tafel-action-pulse');
        setTimeout(() => btnTafel.classList.remove('tafel-action-pulse'), 3000);
      }
    } else if (event.type === 'learner_correction') {
      this.app?.queueLiveCorrection?.(event.correction);
    } else if (event.type === 'response_done') {
      clearTimeout(this.responseWatchdogTimer);
      this.responseWatchdogTimer = null;
      this.outputDone = true;
      if (this.transport === 'livekit' && this.livekitRoom) {
        this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
      } else {
        this.finishPlaybackIfDone();
      }
      void this.app.refreshMiraHistory?.();
    } else if (event.type === 'interrupted') {
      this.clearOutput();
      this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
    }
  }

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
  }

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
  }

  disconnectOutputChain() {
    for (const node of [this.playbackGain, this.playbackCompressor]) {
      try { node?.disconnect(); } catch (_) { /* already disconnected */ }
    }
    this.playbackGain = null;
    this.playbackCompressor = null;
  }

  finishPlaybackIfDone() {
    if (this.outputDone && !this.sources.size && this.active && !this.userSpeaking) {
      this.send({ type: 'played', turn_id: this.turnId });
      this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
    }
  }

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

  updateTranscript(id, role, text, replace = false) {
    let row = this.rows.get(id);
    if (!row) {
      const element = document.createElement('div');
      element.className = `msg-row ${role} live-transcript`;
      const sender = document.createElement('span');
      sender.className = 'msg-sender';
      sender.textContent = role === 'teacher' ? 'Mira · Live' : 'Du · Live';
      const bubble = document.createElement('div');
      bubble.className = 'msg-bubble';
      element.append(sender, bubble);
      this.app.chatHistoryEl.append(element);
      row = { element, bubble, text: '', role };
      this.rows.set(id, row);
    }
    row.text = replace ? text : row.text + text;
    row.bubble.textContent = row.text;
    if (role === 'teacher') {
      this.app.voice.lastSpokenText = row.text;
      this.app.voice.setReplayAvailable?.(Boolean(row.text));
      this.app.voice.subtitlesText.textContent = row.text;
    }
    this.app.scrollToBottom();
  }

  async connectRealtime(scenario, generation) {
    this.connectOutputChain();
    const pc = new RTCPeerConnection();
    this.pc = pc;
    pc.ontrack = event => {
      if (generation !== this.generation) return;
      const stream = event.streams[0] || new MediaStream([event.track]);
      this.remoteSource = this.audioContext.createMediaStreamSource(stream);
      this.remoteSource.connect(this.analyser);
    };
    this.microphone.getTracks().forEach(track => pc.addTrack(track, this.microphone));
    const channel = pc.createDataChannel('oai-events');
    this.channel = channel;
    channel.onmessage = event => {
      if (generation !== this.generation) return;
      try { this.handleRealtimeEvent(JSON.parse(event.data)); }
      catch (_) { this.fail('Invalid live voice event. Please reconnect.'); }
    };
    channel.onclose = () => { if (generation === this.generation) this.fail('Live connection ended. Start again to reconnect.'); };
    pc.onconnectionstatechange = () => {
      if (generation !== this.generation) return;
      if (pc.connectionState === 'failed') this.fail('Voice connection failed. Check your network and reconnect.');
      if (pc.connectionState === 'disconnected') {
        this.disconnectTimer = setTimeout(() => {
          if (pc.connectionState === 'disconnected') this.fail('Voice connection lost. Please reconnect.');
        }, 5000);
      } else clearTimeout(this.disconnectTimer);
    };
    await pc.setLocalDescription(await pc.createOffer());
    if (generation !== this.generation) return;
    const response = await fetch('/api/mira/live/call', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: this.abort.signal,
      body: JSON.stringify({ sdp: pc.localDescription.sdp, scenario, pace: this.pace.value }),
    });
    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || 'Direct OpenAI voice could not start.');
    }
    const sdp = await response.text();
    if (generation === this.generation) await pc.setRemoteDescription({ type: 'answer', sdp });
  }

  handleRealtimeEvent(event) {
    switch (event.type) {
      case 'session.created': this.ready(); break;
      case 'input_audio_buffer.speech_started':
        this.userSpeaking = true;
        this.replyStartedAt = null;
        this.setStatus('listening', 'Ich höre dir zu…');
        break;
      case 'input_audio_buffer.speech_stopped':
        this.userSpeaking = false;
        this.replyStartedAt = performance.now();
        this.firstAudioMeasured = false;
        this.setStatus('thinking', 'Mira antwortet…');
        break;
      case 'conversation.item.input_audio_transcription.completed':
        this.updateTranscript(event.item_id, 'user', event.transcript, true);
        break;
      case 'response.output_audio_transcript.delta':
        this.updateTranscript(event.item_id, 'teacher', event.delta);
        break;
      case 'response.created': this.responseInProgress = true; break;
      case 'response.done':
        this.responseInProgress = false;
        if (event.response?.status === 'failed') this.detail.textContent = 'The voice response failed. Please try again.';
        break;
      case 'output_audio_buffer.stopped':
      case 'output_audio_buffer.cleared':
        if (!this.userSpeaking) this.setStatus('listening', this.muted ? 'Mikrofon stumm' : 'Du bist dran');
        break;
      case 'error':
        if (event.error?.code !== 'response_cancel_not_active') this.fail(event.error?.message || 'Live voice error.');
        break;
    }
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
    this.microphone = null;
    this.capture = null;
    this.micSource = null;
    this.remoteSource = null;
    this.analyser = null;
    this.audioContext = null;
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
  }
}
