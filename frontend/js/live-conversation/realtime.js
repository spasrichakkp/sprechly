/* Einfach Reden over OpenAI Realtime (WebRTC): SDP exchange and its event stream. */

export const realtimeCall = {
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
  },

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
  },
};
