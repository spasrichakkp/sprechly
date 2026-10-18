/* Modelltest: Hörverstehen. Each text plays as often as telc plays it (B1: 1× / 2× / 2×,
   B2: 1×), without seeking and without a transcript. The server reads it with two voices
   (GET …/clips/{n}/audio); when that fails, the browser's German voice reads the lines
   (GET …/clips/{n}/script). In practice a text may be heard again. */

import { escapeHTML } from '../shared/html.js';
import { singleView } from './layout.js';
import { choiceButtons } from './teile.js';

const TRUE_FALSE = ['r', 'f'];
const TF_LABELS = { r: 'richtig', f: 'falsch' };

export const hoeren = {
  clipKey(sectionKey, clip) {
    return `${this.paper?.id}:${sectionKey}:${clip}`;
  },

  playsLeft(section, clip) {
    if (this.paper.mode !== 'full') return Infinity;
    return Math.max(0, section.plays - (this.audio.plays[this.clipKey(section.section, clip)] || 0));
  },

  renderHoeren(section) {
    const answers = this.answers[section.section] || {};
    const { clips, statements } = section.content;
    const playsText = section.plays === 1 ? 'einmal' : `${section.plays}-mal`;
    const rule = this.paper.mode === 'full'
      ? `Sie hören jeden Text ${playsText}. Lesen Sie zuerst die Aussagen, dann starten Sie den Text.`
      : `In der Prüfung hören Sie jeden Text ${playsText}. Hier im Übungsmodus dürfen Sie wiederholen.`;
    const cards = clips.map(clip => {
      const items = statements.filter(statement => statement.clip === clip.index);
      return `
        <article class="mx-clip" data-clip="${clip.index}">
          <header class="mx-clip-head">
            <h4>${escapeHTML(clip.title)}</h4>
            <span class="mx-clip-controls" id="mx-clip-${clip.index}">${this.clipControls(section, clip.index)}</span>
          </header>
          <div class="mx-clip-progress" aria-hidden="true"><span id="mx-clip-bar-${clip.index}"></span></div>
          ${items.map(statement => `
            <div class="mx-statement${answers[String(statement.number)] ? ' is-answered' : ''}" data-item="${statement.number}">
              <p><span class="mx-item-number">${statement.number}</span><span>${escapeHTML(statement.text)}</span></p>
              ${choiceButtons(statement.number, TRUE_FALSE, answers[String(statement.number)], TF_LABELS)}
            </div>`).join('')}
        </article>`;
    }).join('');
    return singleView(section.section, `<p class="mx-rule">${escapeHTML(rule)}</p>${cards}`, 'mx-pane--narrow');
  },

  clipControls(section, clip) {
    const key = this.clipKey(section.section, clip);
    if (this.audio.playing === key) {
      return this.paper.mode === 'full'
        ? '<span class="mx-playing" aria-live="polite">▶ läuft …</span>'
        : '<button type="button" class="mx-play" data-action="stop">■ Stopp</button>';
    }
    if (this.audio.loading === key) return '<span class="mx-playing">Wird geladen …</span>';
    const left = this.playsLeft(section, clip);
    if (left <= 0) return '<span class="mx-muted">schon gehört</span>';
    const count = left === Infinity ? '' : ` <span class="mx-muted">(noch ${left}×)</span>`;
    return `<button type="button" class="mx-play" data-action="play" data-clip="${clip}">▶ Abspielen</button>${count}`;
  },

  refreshClipControls() {
    const section = this.sectionOf(this.current);
    if (!section || section.skill !== 'hoeren' || !section.content) return;
    for (const clip of section.content.clips) {
      const slot = this.root.querySelector(`#mx-clip-${clip.index}`);
      if (slot) slot.innerHTML = this.clipControls(section, clip.index);
    }
  },

  async playClip(sectionKey, clip) {
    const section = this.sectionOf(sectionKey);
    if (!section || this.audio.playing || this.audio.loading || this.playsLeft(section, clip) <= 0) return;
    const key = this.clipKey(sectionKey, clip);
    const base = `/papers/${this.paper.id}/sections/${sectionKey}/clips/${clip}`;
    this.audio.loading = key;
    this.refreshClipControls();
    let url = this.audio.urls[key];
    if (!url) {
      try {
        const resp = await this.fetchImpl(`/api/mira/mock-exam${base}/audio`);
        if (resp.ok) {
          url = this.win.URL.createObjectURL(await resp.blob());
          this.audio.urls[key] = url;
        } else if (resp.status === 409) {
          const body = await resp.json().catch(() => ({}));
          this.audio.loading = null;
          this.audio.plays[key] = section.plays;
          this.refreshClipControls();
          this.announce(body.detail || 'Dieser Text wurde schon abgespielt.');
          return;
        }
      } catch (err) {
        console.warn('[Modelltest] Audio failed:', err);
      }
    }
    this.audio.loading = null;
    this.audio.plays[key] = (this.audio.plays[key] || 0) + 1;
    this.audio.playing = key;
    this.refreshClipControls();
    const finished = () => {
      if (this.audio.playing !== key) return;
      this.audio.playing = null;
      this.audio.player = null;
      this.refreshClipControls();
    };
    if (url) {
      const player = new this.win.Audio(url);
      this.audio.player = player;
      // Progress only (no seeking, as in the exam).
      player.addEventListener('timeupdate', () => {
        const bar = this.root.querySelector(`#mx-clip-bar-${clip}`);
        if (bar && player.duration) bar.style.width = `${Math.min(100, (player.currentTime / player.duration) * 100)}%`;
      });
      player.addEventListener('ended', finished);
      player.addEventListener('error', finished);
      player.play().catch(finished);
      return;
    }
    await this.speakScript(base, finished);
  },

  /* The server could not render the audio: the browser's German voice reads the lines. */
  async speakScript(base, finished) {
    const result = await this.request(`${base}/script`);
    const synth = this.win.speechSynthesis;
    if (!result.ok || !synth || !this.win.SpeechSynthesisUtterance) {
      this.announce(result.error || 'Der Hörtext kann gerade nicht abgespielt werden.');
      finished();
      return;
    }
    const voices = (synth.getVoices?.() || []).filter(voice => voice.lang?.toLowerCase().startsWith('de'));
    const lines = result.body.lines || [];
    lines.forEach((line, index) => {
      const utterance = new this.win.SpeechSynthesisUtterance(line.text);
      utterance.lang = 'de-DE';
      utterance.rate = 0.95;
      const pick = voices.find(voice => (line.voice === 'male') === /conrad|markus|stefan|male|mann|yannick|hans/i.test(voice.name));
      if (pick || voices[0]) utterance.voice = pick || voices[0];
      if (index === lines.length - 1) {
        utterance.onend = finished;
        utterance.onerror = finished;
      }
      synth.speak(utterance);
    });
    if (!lines.length) finished();
  },

  stopClip() {
    const playing = this.audio.playing;
    this.audio.player?.pause?.();
    this.audio.player = null;
    this.audio.playing = null;
    this.win.speechSynthesis?.cancel?.();
    if (playing) this.refreshClipControls();
  },
};
