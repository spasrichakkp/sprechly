/* The practice of several fixes in a row (a Tafel card, the newest corrections, a speaking
   report), one at a time in a dialog, with a short summary at the end. */
import { escapeHTML } from './html.js';
import { mountFixPractice } from './fix-practice.js';

let dialog = null;

function ensureDialog() {
  if (dialog) return dialog;
  dialog = document.createElement('dialog');
  dialog.className = 'fx-dialog';
  dialog.setAttribute('aria-labelledby', 'fx-dialog-title');
  dialog.innerHTML = `
    <header class="fx-dialog-head">
      <div>
        <p class="fx-dialog-kicker">Selbst korrigieren</p>
        <h2 id="fx-dialog-title"></h2>
      </div>
      <span class="fx-dialog-count" aria-live="polite"></span>
      <button class="fx-dialog-close" type="button" aria-label="Schließen">×</button>
    </header>
    <div class="fx-dialog-body"></div>
    <footer class="fx-dialog-foot">
      <button class="fx-dialog-next" type="button"></button>
    </footer>`;
  document.body.append(dialog);
  dialog.querySelector('.fx-dialog-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
  return dialog;
}

/** Opens the practice of tasks (practice-tasks.js) at startIndex; summaryNote ends the summary,
    onClose runs when the dialog closes. */
export function openFixPracticeDialog(tasks, { title = 'Wie ist es richtig?', startIndex = 0, summaryNote = '', onClose = null, ...widgetOptions } = {}) {
  const list = (tasks || []).filter(task => task?.right);
  if (!list.length) return;
  const box = ensureDialog();
  const body = box.querySelector('.fx-dialog-body');
  const count = box.querySelector('.fx-dialog-count');
  const next = box.querySelector('.fx-dialog-next');
  box.querySelector('#fx-dialog-title').textContent = title;
  const outcomes = new Array(list.length).fill('open');
  let index = Math.min(Math.max(0, startIndex), list.length - 1);
  let widget = null;

  const showSummary = () => {
    widget?.destroy();
    widget = null;
    const own = outcomes.filter(outcome => outcome === 'correct' || outcome === 'accepted').length;
    const shown = outcomes.filter(outcome => outcome === 'revealed').length;
    const skipped = outcomes.filter(outcome => outcome === 'open').length;
    count.textContent = '';
    body.innerHTML = `
      <div class="fx-summary">
        <p class="fx-summary-big">${own === list.length ? 'Alles selbst korrigiert! 🎉' : 'Geschafft.'}</p>
        <p>${own} von ${list.length} selbst gelöst${shown ? ` · ${shown} ${shown === 1 ? 'Lösung' : 'Lösungen'} angesehen` : ''}${skipped ? ` · ${skipped} übersprungen` : ''}.</p>
        ${summaryNote ? `<p class="fx-compare-note">${escapeHTML(summaryNote)}</p>` : ''}
      </div>`;
    next.textContent = 'Schließen';
    next.onclick = () => box.close();
    next.focus();
  };

  const show = () => {
    widget?.destroy();
    count.textContent = list.length > 1 ? `${index + 1} von ${list.length}` : '';
    const last = index === list.length - 1;
    const label = done => (done ? (last ? (list.length > 1 ? 'Ergebnis →' : 'Fertig') : 'Weiter →') : 'Überspringen');
    next.textContent = label(false);
    widget = mountFixPractice(body, list[index], {
      ...widgetOptions,
      autofocus: true,
      onChange: result => {
        outcomes[index] = result.outcome;
        next.textContent = label(result.done);
        if (result.done) next.focus();
      }
    });
    next.onclick = () => {
      if (!last) { index += 1; show(); return; }
      if (list.length > 1) showSummary();
      else box.close();
    };
  };

  box.onclose = () => { widget?.destroy(); widget = null; onClose?.(); };
  show();
  if (!box.open) box.showModal();
}
