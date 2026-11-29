/* Modelltest downloads: the paper as a printable PDF (Teile, Antwortbogen and, once
   scored, the solutions) and the Hören texts as MP3 files in a ZIP. A full paper's audio
   is only given after it is handed in (the server counts every play until then); a
   practice paper's audio at any time. Both are built on the server and saved here. */

import { escapeHTML } from '../shared/html.js';

const EXPORT_BASE = '/api/mira/mock-exam/papers';
const FALLBACK_NAMES = Object.freeze({ pdf: 'Sprechly-Schriftliche-Pruefung.pdf', audio: 'Sprechly-Hoertexte.zip' });

/* The file name from `Content-Disposition: attachment; filename="…"`. */
export function attachmentName(header) {
  const match = /filename="?([^";]+)"?/i.exec(String(header || ''));
  return match ? match[1].trim() : '';
}

export const downloads = {
  hasAudio() {
    return Boolean(this.paper?.sections.some(section => section.skill === 'hoeren' && section.content));
  },

  audioLocked() {
    return this.paper?.mode === 'full' && this.paper?.status !== 'scored';
  },

  /* The download buttons; `compact` is the PDF button in the exam header. */
  downloadButtons(compact = false) {
    if (!this.paper) return '';
    const busy = this.downloading;
    if (compact) {
      return `<button type="button" class="mx-tool" data-action="download" data-kind="pdf"${busy.pdf ? ' disabled aria-busy="true"' : ''}
        title="Aufgaben als PDF herunterladen (ohne Lösungen)" aria-label="Aufgaben als PDF herunterladen">${busy.pdf ? '…' : '↓ PDF'}</button>`;
    }
    const pdf = `<button type="button" class="mx-btn mx-download" data-action="download" data-kind="pdf"${busy.pdf ? ' disabled aria-busy="true"' : ''}>
      ${busy.pdf ? '<span class="mx-spinner mx-spinner--small" aria-hidden="true"></span>PDF wird erstellt …' : '↓ PDF herunterladen'}</button>`;
    let audio = '';
    if (this.hasAudio()) {
      const locked = this.audioLocked();
      audio = `<button type="button" class="mx-btn mx-download" data-action="download" data-kind="audio"${busy.audio || locked ? ' disabled' : ''}${busy.audio ? ' aria-busy="true"' : ''}
        ${locked ? 'title="Die Hörtexte gibt es nach der Abgabe, damit jeder Text nur so oft läuft wie in der Prüfung."' : ''}>
        ${busy.audio ? '<span class="mx-spinner mx-spinner--small" aria-hidden="true"></span>Hörtexte werden erstellt …' : '↓ Hörtexte (MP3, ZIP)'}</button>`;
      if (locked) audio += '<span class="mx-muted mx-download-hint">Hörtexte nach der Abgabe</span>';
    }
    const note = this.downloadNote ? `<p class="mx-download-note" role="status">${escapeHTML(this.downloadNote)}</p>` : '';
    return `${pdf}${audio}${note}`;
  },

  downloadsHTML() {
    return `<div class="mx-downloads" data-downloads="full">${this.downloadButtons()}</div>`;
  },

  refreshDownloads() {
    this.root.querySelectorAll('[data-downloads]').forEach(box => {
      box.innerHTML = this.downloadButtons(box.dataset.downloads === 'compact');
    });
  },

  async download(kind) {
    if (!this.paper || !FALLBACK_NAMES[kind] || this.downloading[kind]) return;
    if (kind === 'audio' && this.audioLocked()) return;
    this.downloading[kind] = true;
    this.downloadNote = kind === 'audio' ? 'Die Hörtexte werden gesprochen und gepackt. Das kann bis zu zwei Minuten dauern.' : '';
    this.refreshDownloads();
    try {
      const resp = await this.fetchImpl(`${EXPORT_BASE}/${encodeURIComponent(this.paper.id)}/export/${kind}`);
      if (!resp.ok) {
        const data = await resp.json().catch(() => ({}));
        this.downloadNote = typeof data.detail === 'string' ? data.detail : 'Der Download ist gerade nicht möglich.';
        return;
      }
      const name = attachmentName(resp.headers?.get?.('Content-Disposition')) || FALLBACK_NAMES[kind];
      this.saveBlob(await resp.blob(), name);
      this.downloadNote = '';
      this.announce(`${name} wird gespeichert.`);
    } catch (err) {
      console.warn('[Modelltest] Download failed:', err);
      this.downloadNote = 'Keine Verbindung zum Server.';
    } finally {
      this.downloading[kind] = false;
      this.refreshDownloads();
    }
  },

  saveBlob(blob, name) {
    const doc = this.win.document;
    const url = this.win.URL.createObjectURL(blob);
    const link = doc.createElement('a');
    link.href = url;
    link.download = name;
    link.rel = 'noopener';
    doc.body.appendChild(link);
    link.click();
    link.remove();
    this.win.setTimeout?.(() => this.win.URL.revokeObjectURL(url), 60000);
  },
};
