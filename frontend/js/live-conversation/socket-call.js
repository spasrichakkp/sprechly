/* Einfach Reden over a WebSocket provider (Pipecat, OpenRouter, Gemini): connection, reconnects and microphone capture. */

export const socketCall = {
  async connectOpenRouter(scenario, generation) {
    return this.connectLiveSocket('openrouter', scenario, generation);
  },

  async connectLiveSocket(endpoint, scenario, generation) {
    if (endpoint === 'pipecat' || endpoint === 'livekit') clearTimeout(this.connectTimer);
    if (!this.capture) {
      await this.captureContext.audioWorklet.addModule('/js/live-capture-worklet.js');
      if (generation !== this.generation) return;
      this.connectOutputChain();
      this.capture = new AudioWorkletNode(this.captureContext, 'mira-capture');
      this.capture.port.onmessage = event => {
        if (generation === this.generation && this.active && (!this.muted || this.transport === 'pipecat' || this.transport === 'livekit')) this.captureFrame(event.data);
      };
      this.micSource = this.captureContext.createMediaStreamSource(this.microphone);
      this.micSource.connect(this.capture);
      // Worklet output is silent; connecting it keeps capture running across browsers.
      this.capture.connect(this.captureContext.destination);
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
      const startMessage = { scenario, sample_rate: this.captureContext.sampleRate, pace: this.pace.value };
      if (endpoint === 'pipecat' || endpoint === 'livekit') {
        const voiceSettings = this.app.speech.calculateTtsParams();
        startMessage.tts_voice = this.app.speech.neuralVoice;
        startMessage.tts_rate = voiceSettings.rateParam;
        startMessage.tts_volume = voiceSettings.volumeParam;
        startMessage.tts_pitch = voiceSettings.pitchParam;
        startMessage.initial_turn_id = this.turnId;
        startMessage.conversation_id = this.app.currentConversationId || undefined;
        startMessage.teaching_mode = this.app.correctionMode === 'guided_practice' ? 'teacher' : 'partner';
        startMessage.tafel_session_id = this.app.tafelSessionId || undefined;
        startMessage.brick_goals = this.brickGoals || undefined;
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
  },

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
  },

  ready(event = {}) {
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
    if (this.opener) {
      const opener = this.opener;
      this.opener = null;
      this.sendText(opener);
    }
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
    // Explicit end plus a bounded session prevent an abandoned open microphone. The server
    // enforces its own limit per connection; this backstop bounds the whole call, including
    // reconnects, and fires just after the server's limit so its message is shown first.
    if (!this.sessionTimer) {
      const maxDurationSecs = Number(event.call_limits?.max_duration_secs) || 30 * 60;
      const maxMinutes = Math.round(maxDurationSecs / 60);
      this.sessionTimer = setTimeout(() => {
        this.stop();
        this.detail.textContent = `Die ${maxMinutes}-minütige Sitzung ist beendet. Starte ein neues Gespräch.`;
      }, maxDurationSecs * 1000 + 5000);
    }
  },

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
  },
};
