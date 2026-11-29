/* Einfach Reden over LiveKit (WebRTC): room token, agent start-up and the data channel. */

export const livekitCall = {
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
      tafel_session_id: this.app.tafelSessionId || undefined,
      brick_goals: this.brickGoals || undefined,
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
  },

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
  },
};
