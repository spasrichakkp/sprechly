/* Schriftliche Prüfung: Hörverstehen. Each text plays as often as telc plays it (B1: 1× / 2× / 2×,
   B2: 1×), without seeking and without a transcript. In a timed B2 paper a Teil runs like the
   exam recording: the reading time, then every text once in a row. The server reads it with two voices
   (GET …/clips/{n}/audio); when that fails, the browser's German voice reads the lines
   (GET …/clips/{n}/script). In practice a text may be heard again. The clip plays on the
   learner's speaker, never on a virtual output such as BlackHole (shared/audio-output.js). */

import { escapeHTML } from '../shared/html.js';
import {
  SPEAKER_KEY, SYSTEM_OUTPUT, canChooseSpeaker, chooseSpeaker, listSpeakers, routeToSpeaker,
} from '../shared/audio-output.js';
import { singleView } from './layout.js';
import { choiceButtons } from './teile.js';

const TRUE_FALSE = ['r', 'f'];
const TF_LABELS = { r: 'richtig', f: 'falsch' };

// telc Übungstest 1 Deutsch B2: time to read the statements before the recording (none in Teil 3).
export const READING_SECONDS = Object.freeze({ hoeren_1: 30, hoeren_2: 60, hoeren_3: 0 });
const BETWEEN_TEXTS_MS = 2500;

export const hoeren = {
  clipKey(sectionKey, clip) {
    return `${this.paper?.id}:${sectionKey}:${clip}`;
  },

  isExamListening() {
    return this.paper?.mode === 'full' && this.paper.level === 'B2';
  },

  playsLeft(section, clip) {
    if (this.paper.mode !== 'full') return Infinity;
    return Math.max(0, section.plays - (this.audio.plays[this.clipKey(section.section, clip)] || 0));
  },

  renderHoeren(section) {
    const answers = this.answers[section.section] || {};
    const { clips, statements } = section.content;
    const playsText = section.plays === 1 ? 'einmal' : `${section.plays}-mal`;
    let rule = this.paper.mode === 'full'
      ? `Sie hören jeden Text ${playsText}. Lesen Sie zuerst die Aussagen, dann starten Sie den Text.`
      : `In der Prüfung hören Sie jeden Text ${playsText}. Hier im Übungsmodus dürfen Sie wiederholen.`;
    if (this.isExamListening()) {
      const reading = READING_SECONDS[section.section];
      rule = `Wie in der Prüfung: ${reading ? `${reading} Sekunden Lesezeit, dann ` : ''}${clips.length > 1 ? 'alle Texte' : 'das Gespräch'} `
        + `einmal${clips.length > 1 ? ' nacheinander' : ''}. Die Aufnahme lässt sich nicht anhalten: `
        + 'Wenn Sie den Teil verlassen, ist der laufende Text verloren.';
    }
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
    const speaker = '<div class="mx-speaker" id="mx-speaker" hidden></div>';
    const run = this.isExamListening() ? `<div class="mx-run" id="mx-run">${this.runControls(section)}</div>` : '';
    return singleView(section.section, `<p class="mx-rule">${escapeHTML(rule)}</p>${speaker}${run}${cards}`, 'mx-pane--narrow');
  },

  /* The one control of a Teil in a timed B2 paper. */
  runControls(section) {
    const run = this.audio.run;
    const clips = section.content.clips;
    if (run?.key === section.section) {
      return run.reading > 0
        ? `<p class="mx-run-state"><strong class="mx-run-clock">${run.reading}</strong><span>Lesezeit: Lesen Sie jetzt die Aussagen.</span></p>`
        : '<p class="mx-run-state"><span class="mx-playing">▶ Die Aufnahme läuft.</span></p>';
    }
    const left = clips.filter(clip => this.playsLeft(section, clip.index) > 0);
    if (!left.length) return '<p class="mx-run-state mx-muted">Aufnahme beendet: Sie haben diesen Teil gehört.</p>';
    const label = left.length === clips.length ? 'Teil abspielen' : 'Weiterhören';
    return `<button type="button" class="mx-btn mx-btn--primary" data-action="play-part">▶ ${label}</button>`;
  },

  /* Reading time, then every text that has not been heard yet, in order. Leaving the Teil
     or handing in stops it (stopClip). */
  async playPart(sectionKey) {
    const section = this.sectionOf(sectionKey);
    if (!section || this.audio.run || this.audio.playing || this.audio.loading) return;
    const left = section.content.clips.filter(clip => this.playsLeft(section, clip.index) > 0);
    if (!left.length) return;
    const fromStart = left.length === section.content.clips.length;
    const run = { key: sectionKey, reading: fromStart ? READING_SECONDS[sectionKey] : 0 };
    this.audio.run = run;
    const wait = ms => new Promise(resolve => this.win.setTimeout(resolve, ms));
    while (run.reading > 0 && this.audio.run === run) {
      this.refreshClipControls();
      await wait(1000);
      run.reading -= 1;
    }
    for (const [index, clip] of left.entries()) {
      if (index && this.audio.run === run) await wait(BETWEEN_TEXTS_MS);
      if (this.audio.run !== run) return;
      await this.playClip(sectionKey, clip.index);
      await this.audio.ended;
    }
    if (this.audio.run === run) this.audio.run = null;
    this.refreshClipControls();
  },

  clipControls(section, clip) {
    const key = this.clipKey(section.section, clip);
    if (this.isExamListening()) {
      if (this.audio.playing === key) return '<span class="mx-playing" aria-live="polite">▶ läuft …</span>';
      return `<span class="mx-muted">${this.playsLeft(section, clip) > 0 ? 'folgt' : 'gehört'}</span>`;
    }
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
    const run = this.root.querySelector('#mx-run');
    if (run) run.innerHTML = this.runControls(section);
  },

  async playClip(sectionKey, clip) {
    const section = this.sectionOf(sectionKey);
    if (!section || this.audio.playing || this.audio.loading || this.playsLeft(section, clip) <= 0) return;
    const key = this.clipKey(sectionKey, clip);
    const base = `/papers/${this.paper.id}/sections/${sectionKey}/clips/${clip}`;
    // Resolves when this text has ended or was stopped (playPart waits for it).
    this.audio.ended = new Promise(resolve => { this.audio.end = resolve; });
    const token = {}; // replaced by stopClip: a text still loading then must not start
    this.audio.token = token;
    this.audio.loading = key;
    this.refreshClipControls();
    await this.audio.pending.get(key); // never download a text the preparation is already fetching
    let url = this.audio.urls[key];
    if (!url) {
      try {
        const resp = await this.fetchImpl(`/api/mira/mock-exam${base}/audio`);
        if (resp.ok) {
          url = this.win.URL.createObjectURL(await resp.blob());
          this.audio.urls[key] = url;
        } else if (resp.status === 409) {
          const body = await resp.json().catch(() => ({}));
          if (this.audio.token !== token) return;
          this.audio.loading = null;
          this.audio.plays[key] = section.plays;
          this.refreshClipControls();
          this.announce(body.detail || 'Dieser Text wurde schon abgespielt.');
          this.audio.end();
          return;
        }
      } catch (err) {
        console.warn('[Modelltest] Audio failed:', err);
      }
    }
    if (this.audio.token !== token) return;
    this.audio.loading = null;
    this.audio.plays[key] = (this.audio.plays[key] || 0) + 1;
    this.audio.playing = key;
    this.refreshClipControls();
    const end = this.audio.end;
    const finished = () => {
      if (this.audio.playing !== key) return;
      this.audio.playing = null;
      this.audio.player = null;
      this.refreshClipControls();
      end();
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
      await this.routeHoeren(player);
      if (this.audio.token === token) player.play().catch(finished);
      return;
    }
    await this.speakScript(base, finished, token);
  },

  /* The server could not render the audio: the browser's German voice reads the lines. */
  async speakScript(base, finished, token) {
    const result = await this.request(`${base}/script`);
    if (this.audio.token !== token) return;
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

  /* The outputs and the one Hören plays on. */
  async hoerenSpeaker() {
    if (!canChooseSpeaker(this.win)) return { speakers: [], chosen: SYSTEM_OUTPUT };
    const speakers = await listSpeakers(this.win);
    return { speakers, chosen: chooseSpeaker(speakers, this.readPreference(SPEAKER_KEY, null)) };
  },

  async routeHoeren(player) {
    const { chosen } = await this.hoerenSpeaker();
    await routeToSpeaker(player, chosen);
  },

  /* "Ton über …" picker above the clips, with a warning when the sound goes nowhere audible. */
  async refreshSpeaker() {
    const slot = this.root.querySelector('#mx-speaker');
    if (!slot) return;
    const { speakers, chosen } = await this.hoerenSpeaker();
    const current = speakers.find(speaker => speaker.deviceId === chosen);
    const named = speakers.filter(speaker => speaker.label);
    if (named.length < 2 && !current?.isVirtual) {
      slot.hidden = true;
      return;
    }
    const options = named.map(speaker => {
      const name = speaker.isSystem ? `Systemausgabe (${speaker.label})` : speaker.label;
      const note = speaker.isVirtual ? ' · virtuell, nicht hörbar' : '';
      return `<option value="${escapeHTML(speaker.deviceId)}"${speaker.deviceId === chosen ? ' selected' : ''}>${escapeHTML(name + note)}</option>`;
    }).join('');
    const warning = current?.isVirtual
      ? `<p class="mx-speaker-warn" role="status">„${escapeHTML(current.label)}“ ist ein virtuelles Gerät: Sie hören nichts, obwohl eine Bildschirmfreigabe den Ton überträgt. Wählen Sie Ihren Lautsprecher oder Kopfhörer.</p>`
      : '';
    slot.innerHTML = `<label>Ton über <select data-action="speaker">${options}</select></label>${warning}`;
    slot.hidden = false;
  },

  async chooseHoerenSpeaker(deviceId) {
    this.writePreference(SPEAKER_KEY, deviceId);
    await routeToSpeaker(this.audio.player, deviceId); // a running clip moves at once
    await this.refreshSpeaker();
  },

  stopClip() {
    const playing = this.audio.playing;
    const running = this.audio.run;
    this.audio.run = null;
    this.audio.token = null;
    this.audio.loading = null;
    this.audio.end?.();
    this.audio.player?.pause?.();
    this.audio.player = null;
    this.audio.playing = null;
    this.win.speechSynthesis?.cancel?.();
    if (playing || running) this.refreshClipControls();
  },
};
