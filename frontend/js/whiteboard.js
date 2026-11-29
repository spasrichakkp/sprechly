/**
 * Miro-Style Interactive Shared Whiteboard ("Tafel") - V2
 * Features:
 * - Infinite pan & zoom dot-grid canvas with smooth PointerEvents API
 * - Sticky, intuitive toolbar with keyboard shortcuts (V, H, N, S, P, M, E, ⌘Z)
 * - Intelligent collision-avoidance layout: Satzklammer and notes NEVER overlap!
 * - Click-to-place sticky notes and interactive item selection
 * - Smooth quadratic bezier freehand drawing (Pen, Highlighter, Eraser) with Undo
 * - Live AI Teacher Drawing & Animation: Mira moves her pointer and draws/writes step-by-step while explaining!
 * - Real-time SQLite persistence & "Ask Mira" triggers
 */

import { createTafelSessionId } from './whiteboard/session-labels.js';
import { LEARNER_ERROR_LABELS } from './whiteboard/correction-markup.js';
import { installMethods } from './shared/methods.js';
import { boardSessions } from './whiteboard/sessions.js';
import { boardTools } from './whiteboard/tools.js';
import { boardLayout } from './whiteboard/layout.js';
import { boardPointer } from './whiteboard/pointer.js';
import { boardDrawing } from './whiteboard/drawing.js';
import { boardCards } from './whiteboard/cards.js';
import { boardCorrections } from './whiteboard/corrections.js';
import { boardTeacher } from './whiteboard/teacher.js';
import { boardSync } from './whiteboard/sync.js';

export class MiraWhiteboard {
  constructor(containerId = 'whiteboard-canvas-container', { sessionId = null } = {}) {
    this.container = document.getElementById(containerId);
    // One Tafel per session; a session is one page load of the app. The board shows
    // this page's session unless the learner opens an earlier one.
    this.currentSessionId = sessionId || createTafelSessionId();
    this.viewSessionId = this.currentSessionId;
    this.sessions = [];
    this.loadToken = 0;
    this.panX = 80;
    this.panY = 60;
    this.zoom = 1.0;
    this.isPanning = false;
    this.panStartX = 0;
    this.panStartY = 0;
    this.currentTool = 'select'; // Selection, notes, freehand, and shape tools.
    this.currentColor = '#fef08a'; // pastel yellow default
    this.items = new Map(); // id -> item data
    this.selectedItemId = null;
    this.currentScenarioId = 'flat_hunting';

    // Freehand drawing state
    this.isDrawing = false;
    this.drawingCanvas = null;
    this.drawingCtx = null;
    this.previewCanvas = null;
    this.previewCtx = null;
    this.currentStroke = [];
    this.drawingStrokes = []; // saved strokes
    this.strokeUndoStack = [];

    if (this.container) {
      this.init();
    }
  }

  init() {
    this.container.innerHTML = `
      <div class="wb-toolbar" id="wb-toolbar">
        <div class="wb-tool-group">
          <button class="wb-btn active" data-tool="select" title="Auswählen & Bewegen [V]"><span>↖</span> Zeiger<span class="wb-kbd-badge">V</span></button>
          <button class="wb-btn" data-tool="pan" title="Tafel verschieben (Hand) [H]"><span>✋</span> Hand<span class="wb-kbd-badge">H</span></button>
        </div>
        <div class="wb-divider"></div>
        <div class="wb-tool-group">
          <button class="wb-btn" data-tool="sticky" id="btn-add-sticky" title="Notiz erstellen [N]"><span>📝</span> Notiz<span class="wb-kbd-badge">N</span></button>
          <div class="wb-color-picker" id="wb-color-picker">
            <span class="wb-color-dot active" data-color="#fef08a" style="background:#fef08a;" title="Gelb"></span>
            <span class="wb-color-dot" data-color="#bbf7d0" style="background:#bbf7d0;" title="Grün"></span>
            <span class="wb-color-dot" data-color="#bae6fd" style="background:#bae6fd;" title="Blau"></span>
            <span class="wb-color-dot" data-color="#fbcfe8" style="background:#fbcfe8;" title="Rosa"></span>
            <span class="wb-color-dot" data-color="#e9d5ff" style="background:#e9d5ff;" title="Lila"></span>
          </div>
        </div>
        <div class="wb-divider"></div>
        <div class="wb-tool-group">
          <button class="wb-btn" data-tool="bracket" id="btn-add-bracket" title="Deutsche Satzklammer (V2-Regel) [S]">
            <span>📐</span> Satzklammer<span class="wb-kbd-badge">S</span>
          </button>
        </div>
        <div class="wb-divider"></div>
        <div class="wb-tool-group">
          <button class="wb-btn" data-tool="pen" title="Stift (Freihand) [P]"><span>✏️</span> Stift<span class="wb-kbd-badge">P</span></button>
          <button class="wb-btn" data-tool="highlighter" title="Textmarker [M]"><span>🖍️</span> Marker<span class="wb-kbd-badge">M</span></button>
          <button class="wb-btn" data-tool="eraser" title="Radiergummi [E]"><span>🧹</span> Radierer<span class="wb-kbd-badge">E</span></button>
        </div>
        <div class="wb-divider"></div>
        <div class="wb-tool-group wb-shape-tools" aria-label="Formen zeichnen">
          <button class="wb-btn" data-tool="arrow" title="Pfeil zeichnen"><span>↗</span> Pfeil</button>
          <button class="wb-btn" data-tool="rectangle" title="Rechteck zeichnen"><span>▱</span> Rahmen</button>
          <button class="wb-btn" data-tool="ellipse" title="Kreis oder Ellipse zeichnen"><span>◯</span> Kreis</button>
        </div>
        <div class="wb-divider"></div>
        <div class="wb-tool-group wb-zoom-group">
          <button class="wb-btn" id="btn-undo" title="Zeichnung rückgängig [⌘Z / Strg+Z]"><span>↩</span></button>
          <button class="wb-btn" id="btn-zoom-out" title="Verkleinern [−]"><span>−</span></button>
          <span class="wb-zoom-label" id="wb-zoom-val">100%</span>
          <button class="wb-btn" id="btn-zoom-in" title="Vergrößern [+]"><span>+</span></button>
          <button class="wb-btn" id="btn-zoom-reset" title="Ansicht zentrieren"><span>⤾</span></button>
        </div>
        <div class="wb-tool-group wb-right-actions" style="margin-left:auto;">
          <button class="wb-btn btn-danger" id="btn-clear-board" title="Tafel leeren"><span>🗑️</span> Leeren</button>
        </div>
      </div>

      <div class="wb-session-bar" id="wb-session-bar">
        <label for="wb-session-select">Sitzung</label>
        <select id="wb-session-select" title="Korrekturen einer früheren Sitzung ansehen"></select>
      </div>
      <p class="wb-empty-hint" id="wb-empty-hint" hidden>Noch nichts an der Tafel in dieser Sitzung. Korrekturen und bessere Sätze aus Einfach Reden und der mündlichen Prüfung erscheinen hier.</p>

      <div class="wb-viewport" id="wb-viewport">
        <div class="wb-surface" id="wb-surface">
          <canvas id="wb-drawing-canvas"></canvas>
          <canvas id="wb-preview-canvas" aria-hidden="true"></canvas>
          <div id="wb-items-layer"></div>
          <!-- Teacher animated drawing pointer -->
          <div class="wb-teacher-cursor" id="wb-teacher-cursor" style="display:none;">
            <span class="wb-teacher-pointer-dot"></span>
            <span id="wb-teacher-status">👩‍🏫 Mira zeichnet...</span>
          </div>
        </div>
        <section class="wb-sentence-focus" id="wb-sentence-focus" aria-live="polite" hidden></section>
      </div>
    `;

    this.viewport = this.container.querySelector('#wb-viewport');
    this.surface = this.container.querySelector('#wb-surface');
    this.itemsLayer = this.container.querySelector('#wb-items-layer');
    this.drawingCanvas = this.container.querySelector('#wb-drawing-canvas');
    this.drawingCtx = this.drawingCanvas.getContext('2d');
    this.previewCanvas = this.container.querySelector('#wb-preview-canvas');
    this.previewCtx = this.previewCanvas.getContext('2d');
    this.sentenceFocus = this.container.querySelector('#wb-sentence-focus');
    this.teacherCursor = this.container.querySelector('#wb-teacher-cursor');
    this.teacherStatus = this.container.querySelector('#wb-teacher-status');
    this.sessionSelect = this.container.querySelector('#wb-session-select');
    this.emptyHint = this.container.querySelector('#wb-empty-hint');
    this.sessionSelect.addEventListener('change', () => this.showSession(this.sessionSelect.value));

    this.resizeCanvas();
    this.updateTransform();
    this.attachEventListeners();
    this.attachKeyboardShortcuts();
    this.renderSessionPicker();
    this.loadBoardItems();
  }

  resizeCanvas() {
    if (!this.drawingCanvas) return;
    this.drawingCanvas.width = 4000;
    this.drawingCanvas.height = 3000;
    this.previewCanvas.width = 4000;
    this.previewCanvas.height = 3000;
    this.redrawAllStrokes();
  }
}

installMethods(MiraWhiteboard, boardSessions, boardTools, boardLayout, boardPointer, boardDrawing, boardCards, boardCorrections, boardTeacher, boardSync);

// app.js reaches the board and its helpers through these globals.
window.MiraWhiteboard = MiraWhiteboard;
window.createTafelSessionId = createTafelSessionId;
window.learnerErrorLabel = category => LEARNER_ERROR_LABELS[category] || null;
