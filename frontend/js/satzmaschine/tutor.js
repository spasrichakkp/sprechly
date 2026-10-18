/* Satzmaschine extras: Mira explains the marked words (KI-Tutor, POST
   /api/mira/satzmaschine/explain on the learner's own key) and the browser reads them aloud. */

import { escapeHTML } from '../shared/html.js';
import { phraseText, sentenceOf } from './model.js';

export const tutor = {
  /* The words the extras act on: the pinned selection, else the active sentence. */
  focusText() {
    const tokens = this.selectedTokens();
    const sentence = tokens[0]?.sentence || sentenceOf(this.reading, this.activeSentenceId);
    return { sentence, text: tokens.length ? phraseText(tokens) : sentence?.text || '' };
  },

  async askTutor() {
    const { sentence, text } = this.focusText();
    const box = this.root.querySelector('#sm-tutor');
    if (!box || !sentence || !text) return;
    const request = (this.tutorRequest || 0) + 1;
    this.tutorRequest = request;
    box.hidden = false;
    box.innerHTML = `<p class="sm-tutor-wait"><span class="sm-spinner" aria-hidden="true"></span>Mira erklärt „${escapeHTML(text)}“ …</p>`;
    let body = {};
    try {
      const resp = await this.fetchImpl('/api/mira/satzmaschine/explain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sentence: sentence.text, selection: text }),
      });
      body = await resp.json().catch(() => ({}));
      if (!resp.ok) body = { error: typeof body.detail === 'string' ? body.detail : 'Mira konnte das gerade nicht erklären.' };
    } catch (err) {
      console.warn('[Satzmaschine] Tutor request failed:', err);
      body = { error: 'Keine Verbindung zum Server. Die Analyse oben bleibt gültig.' };
    }
    if (request !== this.tutorRequest) return; // a newer question (or a new selection) won
    box.innerHTML = body.points?.length
      ? `<p class="sm-cap-inline"><span>Mira (KI-Tutorin) zu „${escapeHTML(text)}“</span>
           <button type="button" class="sm-icon-btn" data-action="close-tutor" aria-label="Erklärung schließen">✕</button></p>
         <ol class="sm-tutor-points">${body.points.map(point => `<li>${escapeHTML(point)}</li>`).join('')}</ol>
         <p class="sm-muted sm-small">KI-Erklärung: kann sich irren. Bei Zweifel frag Mira im Gespräch nach.</p>`
      : `<p class="sm-tutor-error" role="alert">${escapeHTML(body.error || 'Mira hat keine Erklärung geliefert.')}</p>`;
  },

  hideTutor() {
    this.tutorRequest = (this.tutorRequest || 0) + 1;
    const box = this.root.querySelector('#sm-tutor');
    if (box) {
      box.hidden = true;
      box.innerHTML = '';
    }
  },

  speak() {
    const synth = this.win.speechSynthesis;
    const Utterance = this.win.SpeechSynthesisUtterance;
    const { text } = this.focusText();
    if (!synth || !Utterance || !text) {
      if (!synth) this.announce('Dein Browser kann keinen Text vorlesen.');
      return;
    }
    synth.cancel();
    const utterance = new Utterance(text);
    utterance.lang = 'de-DE';
    utterance.rate = 0.92;
    const voice = synth.getVoices?.().find(item => item.lang?.toLowerCase().startsWith('de'));
    if (voice) utterance.voice = voice;
    synth.speak(utterance);
  },
};
