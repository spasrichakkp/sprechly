/**
 * Mira Speech Service
 * Implements:
 * 1. Push-to-Talk Speech Recognition with de-DE language and editable transcript confirmation modal.
 * 2. German Speech Synthesis (TTS) with pitch/rate settings and voice-state coordination.
 */

export class MiraSpeechService {
  constructor(voicePresence) {
    this.voice = voicePresence;
    this.recognition = null;
    this.isListening = false;
    this.germanVoice = null;
    this.speechRate = 1.0;
    this.speechPitch = 1.0;
    
    // UI Elements
    this.btnMic = document.getElementById('btn-mic');
    this.modal = document.getElementById('transcript-modal');
    this.transcriptTextarea = document.getElementById('transcript-text');
    this.btnConfirm = document.getElementById('btn-modal-confirm');
    this.btnCancel = document.getElementById('btn-modal-cancel');
    this.rateSelect = document.getElementById('select-speech-rate');
    this.chatInput = document.getElementById('chat-input');
    this.originalPlaceholder = this.chatInput ? this.chatInput.placeholder : "Schreibe deine Antwort auf Deutsch...";

    this.onTranscriptConfirmed = null; // Callback when user approves transcript

    this.useNeural = true; // Default to ultra-smooth Edge-TTS neural voice
    this.neuralVoice = 'aura-2-viktoria-de'; // Deepgram Aura-2: same voice live and on replay
    this.deliveryStyle = 'didactic'; // 'didactic' | 'conversational' | 'exam'
    this.currentAudioSource = null;

    this.initSpeechRecognition();
    this.initSpeechSynthesis();
    this.bindEvents();
  }

  initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      console.warn("[MiraSpeech] Web Speech Recognition API not supported in this browser.");
      if (this.btnMic) {
        this.btnMic.title = "Spracherkennung im aktuellen Browser nicht verfügbar (bitte Text eingeben)";
        this.btnMic.style.opacity = "0.5";
      }
    }
  }

  createRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) return null;

    const rec = new SpeechRecognition();
    rec.lang = 'de-DE';
    rec.continuous = false;
    rec.interimResults = true;
    rec.maxAlternatives = 1;

    let finalTranscript = "";

    rec.onstart = () => {
      this.isListening = true;
      finalTranscript = "";
      if (this.btnMic) {
        this.btnMic.classList.add('listening');
        this.btnMic.title = "Zuhören läuft... Klicke zum Stoppen";
      }
      if (this.chatInput) {
        this.chatInput.placeholder = "🎙️ Höre zu... Sprich jetzt auf Deutsch";
      }
      this.voice.setListening();
    };

    rec.onresult = (event) => {
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        if (event.results[i].isFinal) {
          finalTranscript += event.results[i][0].transcript;
        } else {
          interim += event.results[i][0].transcript;
        }
      }
      const preview = (finalTranscript || interim).trim();
      if (this.transcriptTextarea && preview) {
        this.transcriptTextarea.value = preview;
      }
      if (this.chatInput && preview) {
        this.chatInput.placeholder = `🎙️ ${preview}`;
      }
    };

    rec.onerror = (event) => {
      console.warn("[MiraSpeech] Recognition error:", event.error);
      const errorMessages = {
        'not-allowed': 'Mikrofon-Zugriff verweigert. Bitte in den Browsereinstellungen erlauben.',
        'audio-capture': 'Kein Mikrofon gefunden oder Audio-Eingang blockiert.',
        'no-speech': 'Keine Sprache erkannt. Bitte erneut versuchen.',
        'network': 'Netzwerkfehler bei Spracherkennung. Verbindung prüfen.',
        'service-not-allowed': 'Spracherkennungsdienst in diesem Browser nicht verfügbar.',
      };
      const userMsg = errorMessages[event.error] || `Spracherkennungsfehler: ${event.error}`;
      if (this.chatInput && event.error !== 'no-speech' && event.error !== 'aborted') {
        this.chatInput.placeholder = userMsg;
        setTimeout(() => {
          if (this.chatInput && !this.isListening) {
            this.chatInput.placeholder = this.originalPlaceholder;
          }
        }, 5000);
      }
      this.stopListening();
    };

    rec.onend = () => {
      this.isListening = false;
      if (this.btnMic) {
        this.btnMic.classList.remove('listening');
        this.btnMic.title = "Einzelne Sprachnachricht mit Transkriptprüfung";
      }
      if (this.chatInput) {
        this.chatInput.placeholder = this.originalPlaceholder;
      }
      this.voice.setIdle();

      // If we captured something, open the confirmation modal
      const captured = (finalTranscript || (this.transcriptTextarea ? this.transcriptTextarea.value : "")).trim();
      if (captured && !this.isLiveSession) {
        this.openTranscriptModal(captured);
      }
    };

    return rec;
  }

  initSpeechSynthesis() {
    if (!('speechSynthesis' in window)) {
      console.warn("[MiraSpeech] Speech Synthesis not supported in this browser.");
      return;
    }

    const loadVoices = () => {
      const voices = window.speechSynthesis.getVoices();
      // Look for smooth, natural German female voices first
      const deVoices = voices.filter(v => v.lang.startsWith('de') || v.lang === 'de-DE' || v.lang === 'de_DE');
      
      this.germanVoice = deVoices.find(v => v.name.includes('Katja') || v.name.includes('Amala') || v.name.includes('Google Deutsch')) ||
                         deVoices.find(v => v.name.includes('Enhanced') || v.name.includes('Premium') || v.name.includes('Natural')) ||
                         deVoices.find(v => v.name.includes('Petra') || v.name.includes('Marlene') || v.name.includes('Anna')) ||
                         deVoices[0] ||
                         voices[0];
      if (this.germanVoice) {
        console.log(`[MiraSpeech] Selected Browser German voice: ${this.germanVoice.name} (${this.germanVoice.lang})`);
      }
    };

    loadVoices();
    if (window.speechSynthesis.onvoiceschanged !== undefined) {
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }
  }

  bindEvents() {
    // Mic push-to-talk button
    if (this.btnMic) {
      this.btnMic.addEventListener('click', () => {
        if (this.isListening) {
          this.stopListening();
        } else {
          this.startListening();
        }
      });
    }

    // Modal actions
    if (this.btnCancel) {
      this.btnCancel.addEventListener('click', () => {
        this.closeTranscriptModal();
      });
    }

    if (this.btnConfirm) {
      this.btnConfirm.addEventListener('click', () => {
        const text = this.transcriptTextarea ? this.transcriptTextarea.value.trim() : "";
        this.closeTranscriptModal();
        if (text && typeof this.onTranscriptConfirmed === 'function') {
          this.onTranscriptConfirmed(text);
        }
      });
    }

    // Speech rate selection
    if (this.rateSelect) {
      this.rateSelect.addEventListener('change', (e) => {
        this.speechRate = parseFloat(e.target.value) || 1.0;
      });
    }

    // Allow Enter key to confirm inside modal textarea
    if (this.transcriptTextarea) {
      this.transcriptTextarea.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          this.btnConfirm.click();
        }
      });
    }
  }

  async startListening() {
    if (this.isLiveSession) return;

    // Check permissions and request microphone access if needed
    if (navigator.mediaDevices?.getUserMedia) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        // Immediately release tracks; SpeechRecognition handles its own audio stream.
        // This ensures the browser's microphone permissions are explicitly unlocked.
        stream.getTracks().forEach(t => t.stop());
      } catch (err) {
        if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
          console.warn("[MiraSpeech] Microphone permission denied via getUserMedia");
          if (this.chatInput) {
            this.chatInput.placeholder = "Mikrofon-Zugriff verweigert. Bitte im Browser erlauben.";
            setTimeout(() => {
              if (this.chatInput && !this.isListening) {
                this.chatInput.placeholder = this.originalPlaceholder;
              }
            }, 5000);
          }
          return;
        }
      }
    }

    // Always create a fresh instance to avoid InvalidStateError on repeat clicks
    try {
      if (this.recognition) {
        try { this.recognition.abort(); } catch (_) {}
      }
      this.recognition = this.createRecognition();
      if (!this.recognition) {
        if (this.chatInput) {
          this.chatInput.placeholder = "Spracherkennung in diesem Browser nicht verfügbar.";
        }
        return;
      }

      if (this.transcriptTextarea) {
        this.transcriptTextarea.value = "";
      }
      this.recognition.start();
    } catch (e) {
      console.warn("[MiraSpeech] Recognition start error:", e);
      if (this.chatInput) {
        this.chatInput.placeholder = "Fehler beim Starten des Mikrofons.";
        setTimeout(() => {
          if (this.chatInput && !this.isListening) {
            this.chatInput.placeholder = this.originalPlaceholder;
          }
        }, 4000);
      }
      this.stopListening();
    }
  }

  stopListening() {
    if (this.recognition) {
      try {
        this.recognition.stop();
      } catch (e) {
        try { this.recognition.abort(); } catch (_) {}
      }
    }
    this.isListening = false;
    if (this.btnMic) {
      this.btnMic.classList.remove('listening');
      this.btnMic.title = "Einzelne Sprachnachricht mit Transkriptprüfung";
    }
    if (this.chatInput && !this.isLiveSession) {
      this.chatInput.placeholder = this.originalPlaceholder;
    }
  }

  openTranscriptModal(initialText = "") {
    if (this.transcriptTextarea) {
      this.transcriptTextarea.value = initialText;
    }
    if (this.modal) {
      this.modal.classList.add('open');
      setTimeout(() => {
        if (this.transcriptTextarea) {
          this.transcriptTextarea.focus();
          this.transcriptTextarea.select();
        }
      }, 50);
    }
  }

  closeTranscriptModal() {
    if (this.modal) {
      this.modal.classList.remove('open');
    }
  }

  /**
   * Calculate precise rate, volume, and pitch parameters based on current speed and delivery style.
   */
  calculateTtsParams(rateOverride = null) {
    const rate = rateOverride !== null ? rateOverride : this.speechRate;
    let rateParam = '+0%';
    if (rate < 1.0) {
      rateParam = `-${Math.round((1.0 - rate) * 100)}%`;
    } else if (rate > 1.0) {
      rateParam = `+${Math.round((rate - 1.0) * 100)}%`;
    }

    let volumeParam = '+25%'; // Confident audible delivery
    let pitchParam = '+0Hz';

    if (this.deliveryStyle === 'exam') {
      pitchParam = '+2Hz';
      volumeParam = '+30%';
    } else if (this.deliveryStyle === 'conversational') {
      pitchParam = '+0Hz';
      volumeParam = '+20%';
    } else { // didactic
      pitchParam = '+0Hz';
      volumeParam = '+25%';
    }

    return { rateParam, volumeParam, pitchParam };
  }

  /**
   * Speaks the given German text.
   * Generates ultra-smooth, warm natural speech via /api/mira/tts
   * and plays it through Mira's lightweight voice output.
   */
  async speakGerman(text, onComplete = null, rateOverride = null) {
    if (!text || this.isLiveSession) return;

    this.stopSpeaking();
    const speechGeneration = this.speechGeneration;
    this.ttsAbort = new AbortController();
    const cleanText = text.replace(/[*_#~]/g, '').trim();

    // 1. Try Neural Voice via /api/mira/tts
    if (this.useNeural) {
      try {
        this.voice.setThinking();
        if (this.voice.subtitlesText) {
          this.voice.subtitlesText.textContent = cleanText;
        }

        const { rateParam, volumeParam, pitchParam } = this.calculateTtsParams(rateOverride);
        const ttsUrl = `/api/mira/tts?text=${encodeURIComponent(cleanText)}&voice=${encodeURIComponent(this.neuralVoice)}&rate=${encodeURIComponent(rateParam)}&volume=${encodeURIComponent(volumeParam)}&pitch=${encodeURIComponent(pitchParam)}`;
        
        const resp = await fetch(ttsUrl, { signal: this.ttsAbort.signal });
        if (!resp.ok) throw new Error(`Neural TTS returned ${resp.status}`);

        const arrayBuffer = await resp.arrayBuffer();
        if (this.isLiveSession || speechGeneration !== this.speechGeneration) return;
        const audioContext = await this.voice.resumeAudio();
        if (audioContext?.state === 'running') {
          const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);
          if (this.isLiveSession || speechGeneration !== this.speechGeneration) return;
          await this.voice.speakWithAudio(audioBuffer, cleanText, onComplete);
          return;
        }
        if (audioContext) throw new Error('Mira audio output is not running');
        if (!audioContext) {
          // Play via HTML Audio if Web Audio is unavailable in this browser.
          const blob = new Blob([arrayBuffer], { type: 'audio/mpeg' });
          const audioUrl = URL.createObjectURL(blob);
          const audio = new Audio(audioUrl);
          this.currentAudio = audio;
          this.currentAudioUrl = audioUrl;
          audio.onended = () => {
            this.voice.setIdle();
            this.currentAudio = null;
            URL.revokeObjectURL(audioUrl);
            if (typeof onComplete === 'function') onComplete();
          };
          this.voice.setSpeaking();
          await audio.play();
          return;
        }

      } catch (err) {
        if (err.name === 'AbortError' || this.isLiveSession || speechGeneration !== this.speechGeneration) return;
        console.warn("[MiraSpeech] Neural TTS failed or offline, falling back to Browser voice:", err);
      }
    }

    // 2. Fallback: Browser SpeechSynthesis
    const effectiveRate = rateOverride !== null ? rateOverride : this.speechRate;
    if ('speechSynthesis' in window) {
      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.lang = 'de-DE';
      if (this.germanVoice) {
        utterance.voice = this.germanVoice;
      }
      utterance.rate = this.speechRate;
      utterance.pitch = this.speechPitch;

      utterance.onstart = () => this.voice.speak(cleanText, effectiveRate);

      utterance.onend = () => {
        this.voice.stop();
        this.voice.setIdle();
        if (typeof onComplete === 'function') onComplete();
      };

      utterance.onerror = (e) => {
        console.warn("[MiraSpeech] Utterance error:", e);
        this.voice.stop();
        this.voice.setIdle();
        if (typeof onComplete === 'function') onComplete();
      };

      window.speechSynthesis.speak(utterance);
    } else {
      this.voice.setIdle();
      console.warn('[MiraSpeech] No audio playback method is available in this browser.');
      if (typeof onComplete === 'function') onComplete();
    }
  }

  stopSpeaking() {
    this.speechGeneration = (this.speechGeneration || 0) + 1;
    this.ttsAbort?.abort();
    if (this.currentAudio) {
      this.currentAudio.pause();
      this.currentAudio.onended = null;
      this.currentAudio = null;
    }
    if (this.currentAudioUrl) URL.revokeObjectURL(this.currentAudioUrl);
    this.currentAudioUrl = null;
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    this.voice.stop();
  }

  /**
   * Speak any text directly with optional custom speed override.
   * Useful for re-listening to individual messages or vocabulary words.
   */
  async speakTextDirect(text, rateOverride = null) {
    return this.speakGerman(text, null, rateOverride);
  }
}
