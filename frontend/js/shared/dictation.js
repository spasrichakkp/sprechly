/* One spoken answer through the browser's speech recognition (German). The text goes into an
   input the learner can still edit, so a recognition slip is never scored as a mistake. */

const Recognition = () => (typeof window === 'undefined' ? null : window.SpeechRecognition || window.webkitSpeechRecognition || null);

export function dictationSupported() {
  return Boolean(Recognition());
}

const ERRORS = {
  'not-allowed': 'Mikrofon-Zugriff verweigert. Bitte im Browser erlauben.',
  'service-not-allowed': 'Spracherkennung ist in diesem Browser nicht verfügbar.',
  'audio-capture': 'Kein Mikrofon gefunden.',
  'no-speech': 'Keine Sprache erkannt. Bitte noch einmal.',
  network: 'Netzwerkfehler bei der Spracherkennung.'
};

/** Starts listening; onText(text) while speaking, onEnd(text) once, onError(message). */
export function startDictation({ onText, onEnd, onError, lang = 'de-DE' } = {}) {
  const SpeechRecognition = Recognition();
  if (!SpeechRecognition) {
    onError?.(ERRORS['service-not-allowed']);
    onEnd?.('');
    return { stop() {} };
  }
  const recognition = new SpeechRecognition();
  recognition.lang = lang;
  recognition.continuous = false;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;
  let text = '';
  recognition.onresult = event => {
    let final = '';
    let interim = '';
    for (const result of event.results) {
      if (result.isFinal) final += result[0].transcript;
      else interim += result[0].transcript;
    }
    text = (final || interim).trim();
    onText?.(text);
  };
  recognition.onerror = event => {
    if (event.error !== 'aborted') onError?.(ERRORS[event.error] || `Spracherkennung: ${event.error}`);
  };
  recognition.onend = () => onEnd?.(text);
  try {
    recognition.start();
  } catch (error) {
    onError?.(ERRORS['service-not-allowed']);
    onEnd?.('');
  }
  return {
    stop() {
      try { recognition.stop(); } catch { try { recognition.abort(); } catch { /* already ended */ } }
    }
  };
}
