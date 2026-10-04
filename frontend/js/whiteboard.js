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

class MiraWhiteboard {
  constructor(containerId = 'whiteboard-canvas-container') {
    this.container = document.getElementById(containerId);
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
          <button class="wb-btn" id="btn-undo" title="Zeichnung rückgängig [⌘Z]"><span>↩</span></button>
          <button class="wb-btn" id="btn-zoom-out" title="Verkleinern [−]"><span>−</span></button>
          <span class="wb-zoom-label" id="wb-zoom-val">100%</span>
          <button class="wb-btn" id="btn-zoom-in" title="Vergrößern [+]"><span>+</span></button>
          <button class="wb-btn" id="btn-zoom-reset" title="Ansicht zentrieren"><span>⤾</span></button>
        </div>
        <div class="wb-tool-group wb-right-actions" style="margin-left:auto;">
          <button class="wb-btn btn-danger" id="btn-clear-board" title="Tafel leeren"><span>🗑️</span> Leeren</button>
        </div>
      </div>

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

    this.resizeCanvas();
    this.updateTransform();
    this.attachEventListeners();
    this.attachKeyboardShortcuts();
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

  /* ────────────────────────────────────────────────────────
     1. Tool Selection & Event Listeners
     ──────────────────────────────────────────────────────── */
  attachEventListeners() {
    const toolBtns = this.container.querySelectorAll('.wb-btn[data-tool]');
    toolBtns.forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const tool = btn.dataset.tool;

        // Immediate click actions for sticky/bracket buttons
        if (tool === 'sticky') {
          this.setTool('select');
          this.addNewStickyAtCenter();
          return;
        }
        if (tool === 'bracket') {
          this.setTool('select');
          this.addNewBracketAtAvailableSlot();
          return;
        }

        this.setTool(tool);
      });
    });

    // Color picker
    const dots = this.container.querySelectorAll('.wb-color-dot');
    dots.forEach(dot => {
      dot.addEventListener('click', (e) => {
        e.stopPropagation();
        dots.forEach(d => d.classList.remove('active'));
        dot.classList.add('active');
        this.currentColor = dot.dataset.color;

        // If an item is currently selected, update its color immediately!
        if (this.selectedItemId) {
          const selectedEl = document.getElementById(this.selectedItemId);
          const itemData = this.items.get(this.selectedItemId);
          if (selectedEl && itemData && itemData.item_type === 'sticky') {
            selectedEl.style.backgroundColor = this.currentColor;
            itemData.data.color = this.currentColor;
            this.saveItemBackend(this.selectedItemId, 'sticky', itemData.data);
          }
        }
      });
    });

    // Zoom & Viewport controls
    this.container.querySelector('#btn-zoom-in').addEventListener('click', () => this.setZoom(this.zoom + 0.15));
    this.container.querySelector('#btn-zoom-out').addEventListener('click', () => this.setZoom(this.zoom - 0.15));
    this.container.querySelector('#btn-zoom-reset').addEventListener('click', () => {
      this.panX = 80;
      this.panY = 60;
      this.setZoom(1.0);
    });

    // Undo button
    this.container.querySelector('#btn-undo').addEventListener('click', () => this.undoStroke());

    // Clear board button
    this.container.querySelector('#btn-clear-board').addEventListener('click', () => {
      if (confirm('Möchtest du wirklich alle Notizen und Zeichnungen von der Tafel löschen?')) {
        this.clearBoard();
      }
    });

    // Viewport Pointer Events (High precision 60fps tracking)
    this.viewport.addEventListener('pointerdown', (e) => this.onPointerDown(e));
    window.addEventListener('pointermove', (e) => this.onPointerMove(e));
    window.addEventListener('pointerup', (e) => this.onPointerUp(e));
    window.addEventListener('pointercancel', (e) => this.onPointerUp(e));
    this.sentenceFocus.addEventListener('pointerdown', (e) => e.stopPropagation());
    this.sentenceFocus.addEventListener('wheel', (e) => e.stopPropagation());

    // Mouse Wheel Zoom (Centered on Cursor)
    this.viewport.addEventListener('wheel', (e) => {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.12 : 0.88;
      const rect = this.viewport.getBoundingClientRect();
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;

      const newZoom = Math.min(Math.max(0.3, this.zoom * zoomFactor), 2.5);
      this.panX = mouseX - (mouseX - this.panX) * (newZoom / this.zoom);
      this.panY = mouseY - (mouseY - this.panY) * (newZoom / this.zoom);
      this.zoom = newZoom;
      this.updateTransform();
    }, { passive: false });
  }

  setTool(tool) {
    this.currentTool = tool;
    const toolBtns = this.container.querySelectorAll('.wb-btn[data-tool]');
    toolBtns.forEach(btn => {
      btn.classList.toggle('active', btn.dataset.tool === tool);
    });

    if (tool === 'pan') {
      this.viewport.style.cursor = 'grab';
    } else if (['pen', 'highlighter', 'arrow', 'rectangle', 'ellipse'].includes(tool)) {
      this.viewport.style.cursor = 'crosshair';
    } else if (tool === 'eraser') {
      this.viewport.style.cursor = 'cell';
    } else {
      this.viewport.style.cursor = 'default';
    }
  }

  attachKeyboardShortcuts() {
    window.addEventListener('keydown', (e) => {
      // Don't intercept when user is typing in an input or textarea
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;

      const key = e.key.toLowerCase();

      if (key === 'v') this.setTool('select');
      else if (key === 'h') this.setTool('pan');
      else if (key === 'n') {
        this.setTool('select');
        this.addNewStickyAtCenter();
      } else if (key === 's') {
        this.setTool('select');
        this.addNewBracketAtAvailableSlot();
      } else if (key === 'p') this.setTool('pen');
      else if (key === 'm') this.setTool('highlighter');
      else if (key === 'e') this.setTool('eraser');
      else if ((e.metaKey || e.ctrlKey) && key === 'z') {
        e.preventDefault();
        this.undoStroke();
      } else if (key === 'delete' || key === 'backspace') {
        if (this.selectedItemId) {
          const itemEl = document.getElementById(this.selectedItemId);
          if (itemEl) itemEl.remove();
          this.deleteItemBackend(this.selectedItemId);
          this.items.delete(this.selectedItemId);
          this.selectedItemId = null;
        }
      }
    });
  }

  /* ────────────────────────────────────────────────────────
     2. Smart Collision-Avoidance Layout Engine
     ──────────────────────────────────────────────────────── */
  findAvailablePosition(preferredType = 'sticky', width = 230, height = 190) {
    let candidateX = 120;
    let candidateY = 100;

    if (preferredType === 'sentence_bracket') {
      // Use each rendered card's real height; long sentences can be much taller
      // than the old fixed 210px estimate.
      let maxBottom = 80;
      for (const item of this.items.values()) {
        if (item.item_type === 'sentence_bracket') {
          const top = Number.isFinite(Number(item.data.y)) ? Number(item.data.y) : 120;
          const element = document.getElementById(item.id);
          const renderedHeight = element?.offsetHeight || Math.max(height, 280);
          const bottom = top + renderedHeight;
          if (bottom > maxBottom) {
            maxBottom = bottom;
          }
        }
      }
      candidateX = 120;
      candidateY = maxBottom > 80 ? maxBottom + 28 : 280; // Neat 28px separation
    } else {
      // For stickies: find clean grid column slots
      let slotIndex = 0;
      const existingPositions = Array.from(this.items.values()).map(it => ({
        x: parseFloat(it.data.x) || 0,
        y: parseFloat(it.data.y) || 0
      }));

      while (slotIndex < 30) {
        const col = slotIndex % 3;
        const row = Math.floor(slotIndex / 3);
        const testX = 120 + col * 260;
        const testY = 100 + row * 220;

        // Check distance to existing items
        const collision = existingPositions.some(pos => Math.abs(pos.x - testX) < 180 && Math.abs(pos.y - testY) < 160);
        if (!collision) {
          candidateX = testX;
          candidateY = testY;
          break;
        }
        slotIndex++;
      }
    }

    return { x: candidateX, y: candidateY };
  }

  addNewStickyAtCenter() {
    const center = this.getViewportCenter();
    const pos = this.findAvailablePosition('sticky', 230, 190);
    // Position near viewport center if empty, otherwise in available slot
    const targetX = Math.max(pos.x, center.x - 115);
    const targetY = Math.max(pos.y, center.y - 95);

    this.createStickyNote({
      id: 'sticky-' + Date.now(),
      x: targetX,
      y: targetY,
      color: this.currentColor,
      title: 'Notiz',
      text: 'Neue Notiz hier schreiben...',
      created_by: 'student'
    }, true);
  }

  addNewBracketAtAvailableSlot() {
    const pos = this.findAvailablePosition('sentence_bracket', 580, 170);
    this.createSentenceBracket({
      id: 'bracket-' + Date.now(),
      x: pos.x,
      y: pos.y,
      bracket_data: {
        vorfeld: 'Morgen',
        verb: 'fahre',
        mittelfeld: 'ich mit dem Zug nach Berlin',
        satzende: 'ab.'
      },
      created_by: 'student'
    }, true);
  }

  /* ────────────────────────────────────────────────────────
     3. Pointer Interaction, Pan & Draw Handling
     ──────────────────────────────────────────────────────── */
  onPointerDown(e) {
    // If clicked on toolbar or item controls, do nothing here
    if (e.target.closest('.wb-toolbar')) return;

    // Deselect active item if clicking empty canvas
    if (!e.target.closest('.wb-item')) {
      this.deselectAllItems();
    }

    // Pan with Hand tool or Middle mouse button
    if (this.currentTool === 'pan' || e.button === 1 || e.spaceKey) {
      this.isPanning = true;
      this.panStartX = e.clientX - this.panX;
      this.panStartY = e.clientY - this.panY;
      this.viewport.style.cursor = 'grabbing';
      return;
    }

    // Freehand drawing tools
    if (this.isDrawingTool(this.currentTool)) {
      this.isDrawing = true;
      const surfacePos = this.clientToSurfaceCoords(e.clientX, e.clientY);
      this.currentStroke = [{ x: surfacePos.x, y: surfacePos.y }];
      if (this.isShapeTool(this.currentTool)) {
        this.clearShapePreview();
      } else {
        this.drawPoint(surfacePos.x, surfacePos.y);
      }
    }
  }

  onPointerMove(e) {
    if (this.isPanning) {
      this.panX = e.clientX - this.panStartX;
      this.panY = e.clientY - this.panStartY;
      this.updateTransform();
      return;
    }

    if (this.isDrawing) {
      const surfacePos = this.clientToSurfaceCoords(e.clientX, e.clientY);
      this.currentStroke.push({ x: surfacePos.x, y: surfacePos.y });
      if (this.isShapeTool(this.currentTool)) {
        this.drawShapePreview(this.currentStroke[0], surfacePos);
      } else if (this.currentStroke.length >= 2) {
        this.drawSegment(
          this.currentStroke[this.currentStroke.length - 2],
          surfacePos
        );
      }
    }
  }

  onPointerUp(e) {
    if (this.isPanning) {
      this.isPanning = false;
      this.viewport.style.cursor = this.currentTool === 'pan' ? 'grab' : 'default';
    }

    if (this.isDrawing) {
      this.isDrawing = false;
      if (this.isShapeTool(this.currentTool)) {
        if (this.currentStroke.length >= 2) {
          this.drawingStrokes.push({
            tool: this.currentTool,
            color: this.currentColor,
            points: [this.currentStroke[0], this.currentStroke[this.currentStroke.length - 1]]
          });
          this.redrawAllStrokes();
          this.saveDrawingLayer();
        }
        this.clearShapePreview();
        this.currentStroke = [];
      } else if (this.currentStroke.length > 0) {
        this.drawingStrokes.push({
          tool: this.currentTool,
          color: this.currentColor,
          points: [...this.currentStroke]
        });
        this.currentStroke = [];
        this.saveDrawingLayer();
      }
    }
  }

  clientToSurfaceCoords(clientX, clientY) {
    const rect = this.viewport.getBoundingClientRect();
    return {
      x: (clientX - rect.left - this.panX) / this.zoom,
      y: (clientY - rect.top - this.panY) / this.zoom
    };
  }

  getViewportCenter() {
    const rect = this.viewport.getBoundingClientRect();
    const cx = (rect.width / 2 - this.panX) / this.zoom;
    const cy = (rect.height / 2 - this.panY) / this.zoom;
    return { x: cx, y: cy };
  }

  setZoom(val) {
    this.zoom = Math.min(Math.max(0.3, val), 2.5);
    this.updateTransform();
  }

  isShapeTool(tool) {
    return ['arrow', 'rectangle', 'ellipse'].includes(tool);
  }

  isDrawingTool(tool) {
    return this.isShapeTool(tool) || ['pen', 'highlighter', 'eraser'].includes(tool);
  }

  updateTransform() {
    this.surface.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.zoom})`;
    const zoomLabel = this.container.querySelector('#wb-zoom-val');
    if (zoomLabel) {
      zoomLabel.textContent = Math.round(this.zoom * 100) + '%';
    }
  }

  deselectAllItems() {
    this.itemsLayer.querySelectorAll('.wb-item').forEach(el => el.classList.remove('selected'));
    this.selectedItemId = null;
  }

  selectItem(id) {
    this.deselectAllItems();
    this.selectedItemId = id;
    const el = document.getElementById(id);
    if (el) {
      el.classList.add('selected');
      // Bring to front
      this.itemsLayer.appendChild(el);
    }
  }

  /* ────────────────────────────────────────────────────────
     4. Freehand Drawing & Quadratic Bezier Smoothing
     ──────────────────────────────────────────────────────── */
  drawPoint(x, y) {
    const ctx = this.drawingCtx;
    ctx.save();
    if (this.currentTool === 'highlighter') {
      ctx.globalAlpha = 0.35;
      ctx.fillStyle = this.currentColor;
      ctx.beginPath();
      ctx.arc(x, y, 10, 0, Math.PI * 2);
      ctx.fill();
    } else if (this.currentTool === 'eraser') {
      ctx.globalCompositeOperation = 'destination-out';
      ctx.beginPath();
      ctx.arc(x, y, 16, 0, Math.PI * 2);
      ctx.fill();
    } else {
      ctx.globalAlpha = 0.95;
      ctx.fillStyle = this.currentColor === '#fef08a' ? '#38bdf8' : this.currentColor;
      ctx.beginPath();
      ctx.arc(x, y, 2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  drawSegment(p1, p2) {
    if (!p1 || !p2) return;
    const ctx = this.drawingCtx;
    ctx.save();
    if (this.currentTool === 'highlighter') {
      ctx.globalAlpha = 0.35;
      ctx.lineWidth = 20;
      ctx.strokeStyle = this.currentColor;
    } else if (this.currentTool === 'eraser') {
      ctx.globalCompositeOperation = 'destination-out';
      ctx.lineWidth = 28;
    } else {
      ctx.globalAlpha = 0.95;
      ctx.lineWidth = 3.5;
      ctx.strokeStyle = this.currentColor === '#fef08a' ? '#38bdf8' : this.currentColor;
    }
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y);
    if (this.currentTool === 'rectangle') {
      ctx.strokeRect(p1.x, p1.y, p2.x - p1.x, p2.y - p1.y);
    } else if (this.currentTool === 'ellipse') {
      ctx.ellipse(
        (p1.x + p2.x) / 2,
        (p1.y + p2.y) / 2,
        Math.abs(p2.x - p1.x) / 2,
        Math.abs(p2.y - p1.y) / 2,
        0,
        0,
        Math.PI * 2
      );
      ctx.stroke();
    } else if (this.currentTool === 'arrow') {
      const angle = Math.atan2(p2.y - p1.y, p2.x - p1.x);
      const headLength = 12;
      ctx.lineTo(p2.x, p2.y);
      ctx.moveTo(p2.x, p2.y);
      ctx.lineTo(p2.x - headLength * Math.cos(angle - Math.PI / 6), p2.y - headLength * Math.sin(angle - Math.PI / 6));
      ctx.moveTo(p2.x, p2.y);
      ctx.lineTo(p2.x - headLength * Math.cos(angle + Math.PI / 6), p2.y - headLength * Math.sin(angle + Math.PI / 6));
      ctx.stroke();
    } else {
      ctx.lineTo(p2.x, p2.y);
      ctx.stroke();
    }
    ctx.restore();
  }

  drawShapePreview(start, end) {
    this.clearShapePreview();
    const previousContext = this.drawingCtx;
    this.drawingCtx = this.previewCtx;
    this.drawSegment(start, end);
    this.drawingCtx = previousContext;
  }

  clearShapePreview() {
    this.previewCtx?.clearRect(0, 0, this.previewCanvas.width, this.previewCanvas.height);
  }

  redrawAllStrokes() {
    this.drawingCtx.clearRect(0, 0, this.drawingCanvas.width, this.drawingCanvas.height);
    for (const stroke of this.drawingStrokes) {
      const pts = stroke.points;
      if (!pts || pts.length === 0) continue;
      const prevTool = this.currentTool;
      const prevColor = this.currentColor;
      this.currentTool = stroke.tool;
      this.currentColor = stroke.color;

      if (pts.length === 1) this.drawPoint(pts[0].x, pts[0].y);
      for (let i = 1; i < pts.length; i++) {
        this.drawSegment(pts[i - 1], pts[i]);
      }
      this.currentTool = prevTool;
      this.currentColor = prevColor;
    }
  }

  undoStroke() {
    if (this.drawingStrokes.length > 0) {
      this.strokeUndoStack.push(this.drawingStrokes.pop());
      this.redrawAllStrokes();
      this.saveDrawingLayer();
    }
  }

  /* ────────────────────────────────────────────────────────
     5. Sticky Notes with Drag & Edit
     ──────────────────────────────────────────────────────── */
  createStickyNote(data, saveToBackend = false) {
    const id = data.id || 'sticky-' + Math.random().toString(36).substring(2, 9);
    const existing = document.getElementById(id);
    if (existing) existing.remove();

    // Auto-calculate position if not provided or colliding
    if (data.x === undefined || data.y === undefined) {
      const pos = this.findAvailablePosition('sticky', 230, 190);
      data.x = pos.x;
      data.y = pos.y;
    }

    const note = document.createElement('div');
    note.className = 'wb-item wb-sticky';
    note.id = id;
    note.style.left = `${data.x}px`;
    note.style.top = `${data.y}px`;
    note.style.backgroundColor = data.color || '#fef08a';

    const authorBadge = data.created_by === 'mira' 
      ? '<span class="wb-author-badge mira">👩‍🏫 Mira</span>' 
      : '<span class="wb-author-badge student">👤 Du</span>';

    note.innerHTML = `
      <div class="wb-item-header">
        ${authorBadge}
        <input class="wb-sticky-title" type="text" value="${escapeHtml(data.title || 'Notiz')}" />
        <button class="wb-item-btn wb-btn-delete" title="Löschen [Entf]">✕</button>
      </div>
      <textarea class="wb-sticky-body" placeholder="Schreibe etwas...">${escapeHtml(data.text || '')}</textarea>
      <div class="wb-item-footer">
        <button class="wb-ask-mira-btn" title="Mira bitten, diesen Notiz-Inhalt zu erklären">
          <span>✨</span> Mira fragen
        </button>
      </div>
    `;

    // Make Draggable with PointerCapture
    this.makeItemDraggable(note, id, (newX, newY) => {
      data.x = newX;
      data.y = newY;
      this.saveItemBackend(id, 'sticky', data);
    });

    // Content Edit Handlers
    const titleInput = note.querySelector('.wb-sticky-title');
    const bodyText = note.querySelector('.wb-sticky-body');

    const saveChanges = () => {
      data.title = titleInput.value;
      data.text = bodyText.value;
      this.saveItemBackend(id, 'sticky', data);
    };

    titleInput.addEventListener('input', saveChanges);
    bodyText.addEventListener('input', saveChanges);

    // Delete Button
    note.querySelector('.wb-btn-delete').addEventListener('click', (e) => {
      e.stopPropagation();
      note.remove();
      this.items.delete(id);
      this.deleteItemBackend(id);
      if (this.selectedItemId === id) this.selectedItemId = null;
    });

    // Ask Mira
    note.querySelector('.wb-ask-mira-btn').addEventListener('click', (e) => {
      e.stopPropagation();
      const content = `${titleInput.value}: ${bodyText.value}`;
      this.triggerAskMira(id, content);
    });

    this.itemsLayer.appendChild(note);
    this.items.set(id, { id, item_type: 'sticky', data });

    if (saveToBackend) {
      this.saveItemBackend(id, 'sticky', data);
    }
    return note;
  }

  /* ────────────────────────────────────────────────────────
     6. German Sentence Bracket (Satzklammer)
     ──────────────────────────────────────────────────────── */
  createSentenceBracket(data, saveToBackend = false) {
    const id = data.id || 'bracket-' + Math.random().toString(36).substring(2, 9);
    const existing = document.getElementById(id);
    if (existing) existing.remove();

    // Auto-calculate position to avoid overlapping!
    if (data.x === undefined || data.y === undefined) {
      const pos = this.findAvailablePosition('sentence_bracket', 580, 170);
      data.x = pos.x;
      data.y = pos.y;
    }

    const bd = data.bracket_data || {
      vorfeld: 'Morgen',
      verb: 'fahre',
      mittelfeld: 'ich mit dem Zug',
      satzende: 'ab.'
    };

    const bracket = document.createElement('div');
    bracket.className = 'wb-item wb-bracket';
    bracket.id = id;
    bracket.style.left = `${data.x}px`;
    bracket.style.top = `${data.y}px`;

    const authorBadge = data.created_by === 'mira' 
      ? '<span class="wb-author-badge mira">👩‍🏫 Mira</span>' 
      : '<span class="wb-author-badge student">👤 Du</span>';

    bracket.innerHTML = `
      <div class="wb-item-header">
        ${authorBadge}
        <span class="wb-bracket-heading">Deutsche Satzstruktur (V2-Regel & Satzklammer)</span>
        <button class="wb-item-btn wb-btn-delete" title="Löschen [Entf]">✕</button>
      </div>
      <div class="wb-bracket-grid">
        <div class="wb-bracket-col col-vorfeld">
          <label>Vorfeld (Position 1)</label>
          <input type="text" class="bracket-input vorfeld" value="${escapeHtml(bd.vorfeld || '')}" placeholder="Subjekt / Adverbiale" />
          <small>Thema / Betonung</small>
        </div>
        <div class="wb-bracket-col col-verb" id="${id}-col-verb">
          <label>Verb (Position 2)</label>
          <input type="text" class="bracket-input verb" value="${escapeHtml(bd.verb || '')}" placeholder="Finites Verb" />
          <small>Verb-Position 2 (Herz)</small>
        </div>
        <div class="wb-bracket-col col-mittelfeld">
          <label>Mittelfeld</label>
          <input type="text" class="bracket-input mittelfeld" value="${escapeHtml(bd.mittelfeld || '')}" placeholder="Objekte / TeKaMoLo" />
          <small>Dativ vor Akkusativ</small>
        </div>
        <div class="wb-bracket-col col-satzende">
          <label>Satzende (Klammer)</label>
          <input type="text" class="bracket-input satzende" value="${escapeHtml(bd.satzende || '')}" placeholder="Präfix / Infinitiv" />
          <small>Zweite Verb-Hälfte</small>
        </div>
      </div>
      <div class="wb-item-footer">
        <button class="wb-ask-mira-btn" title="Mira bitten, diesen Satz grammatikalisch zu analysieren">
          <span>✨</span> Mira, Satz prüfen & erklären
        </button>
      </div>
    `;

    this.makeItemDraggable(bracket, id, (newX, newY) => {
      data.x = newX;
      data.y = newY;
      this.saveItemBackend(id, 'sentence_bracket', data);
    });

    // Input handlers
    const inputs = bracket.querySelectorAll('.bracket-input');
    inputs.forEach(inp => {
      inp.addEventListener('input', () => {
        data.bracket_data = {
          vorfeld: bracket.querySelector('.vorfeld').value,
          verb: bracket.querySelector('.verb').value,
          mittelfeld: bracket.querySelector('.mittelfeld').value,
          satzende: bracket.querySelector('.satzende').value
        };
        this.saveItemBackend(id, 'sentence_bracket', data);
      });
    });

    // Delete Button
    bracket.querySelector('.wb-btn-delete').addEventListener('click', (e) => {
      e.stopPropagation();
      bracket.remove();
      this.items.delete(id);
      this.deleteItemBackend(id);
      if (this.selectedItemId === id) this.selectedItemId = null;
    });

    // Ask Mira
    bracket.querySelector('.wb-ask-mira-btn').addEventListener('click', (e) => {
      e.stopPropagation();
      const s = `${bracket.querySelector('.vorfeld').value} ${bracket.querySelector('.verb').value} ${bracket.querySelector('.mittelfeld').value} ${bracket.querySelector('.satzende').value}`.trim();
      this.triggerAskMira(id, `Prüfe bitte diesen deutschen Satz nach der Satzklammer-Regel: '${s}'`);
    });

    this.itemsLayer.appendChild(bracket);
    this.items.set(id, { id, item_type: 'sentence_bracket', data });

    if (saveToBackend) {
      this.saveItemBackend(id, 'sentence_bracket', data);
    }
    return bracket;
  }

  /* Live conversation: mark up the learner's own sentence like a teacher would —
     red pen through the wrong word, the fix handwritten above it, a highlighter
     over the corrected sentence and a short note per fix. */
  drawLearnerCorrection(correction, { animate = true } = {}) {
    const id = correction.id || `learner-correction-${Date.now()}`;
    document.getElementById(id)?.remove();
    const data = {
      original: correction.original || '',
      corrected: correction.corrected || '',
      fixes: Array.isArray(correction.fixes) ? correction.fixes : [],
      sentence_structure: correction.sentence_structure || '',
      turn_id: correction.turn_id
    };
    let maxBottom = 0;
    for (const item of this.items.values()) {
      if (item.item_type !== 'learner_correction') continue;
      const element = document.getElementById(item.id);
      maxBottom = Math.max(maxBottom, (Number(item.data.y) || 0) + (element?.offsetHeight || 240));
    }
    data.x = Number.isFinite(Number(correction.x)) ? Number(correction.x) : 80;
    data.y = Number.isFinite(Number(correction.y)) ? Number(correction.y) : (maxBottom ? maxBottom + 32 : 80);

    const card = document.createElement('article');
    card.className = `wb-item wb-learner-correction ${animate ? 'is-animating' : 'is-static'}`;
    card.id = id;
    card.style.left = `${data.x}px`;
    card.style.top = `${data.y}px`;
    card.innerHTML = buildLearnerCorrectionMarkup(data);
    this.itemsLayer.appendChild(card);
    this.items.set(id, { id, item_type: 'learner_correction', data });
    // Reserve the real handwriting width so neighbouring fixes never overlap.
    const fitHandwriting = () => card.querySelectorAll('.lc-wrong').forEach(wrong => {
      const written = wrong.querySelector('.lc-handwrite');
      if (written?.scrollWidth) wrong.style.minWidth = `${written.scrollWidth + 6}px`;
    });
    fitHandwriting();
    document.fonts?.ready?.then(fitHandwriting);

    this.makeItemDraggable(card, id, (x, y) => {
      data.x = x;
      data.y = y;
      this.saveItemBackend(id, 'learner_correction', { ...data, created_by: 'mira' });
    });
    card.querySelector('.wb-btn-delete')?.addEventListener('click', () => {
      card.remove();
      this.items.delete(id);
      this.deleteItemBackend(id);
    });

    if (animate) {
      const fixCount = Math.max(1, data.fixes.length);
      const totalMs = (fixCount * 1.1 + 2.2) * 1000;
      this.smoothPanTo(data.x + 180, data.y + 60);
      if (this.teacherCursor) {
        this.teacherCursor.style.display = 'flex';
        this.teacherCursor.style.left = `${data.x + 40}px`;
        this.teacherCursor.style.top = `${data.y + 70}px`;
        this.teacherStatus.textContent = '✏️ Mira korrigiert deinen Satz…';
      }
      setTimeout(() => {
        card.classList.replace('is-animating', 'is-static');
        if (this.teacherCursor) this.teacherCursor.style.display = 'none';
      }, totalMs);
    }
    return card;
  }

  showCorrection(correction) {
    const data = {
      original_text: correction.original_text || correction.original || '',
      corrected_text: correction.corrected_text || correction.corrected || correction.corrected_example || '',
      explanation: correction.explanation || correction.reason || '',
      category: correction.category || correction.error_category || 'Grammatik',
      source: correction.source || 'Prüfungstraining',
      created_by: 'student'
    };
    const id = 'sentence-focus';
    this.renderSentenceFocus(id, data);
    this.saveItemBackend(id, 'sentence_correction', data);
  }

  renderSentenceFocus(id, data) {
    if (!this.sentenceFocus) return;
    const original = String(data.original_text || '');
    const corrected = String(data.corrected_text || '');
    const originalTokens = splitSentenceTokens(original);
    const correctedTokens = splitSentenceTokens(corrected);
    const changed = findChangedSentenceTokens(originalTokens, correctedTokens);
    const frame = identifyVerbFrame(corrected);

    this.sentenceFocus.innerHTML = `
      <div class="wb-focus-header">
        <div>
          <span class="wb-focus-eyebrow">${escapeHtml(data.source || 'Miras Tafel')} · SATZ IM FOKUS</span>
          <h3>${escapeHtml(data.category || 'Dein Lernpunkt')}</h3>
        </div>
        <button class="wb-item-btn wb-focus-close" type="button" title="Satzbild schließen" aria-label="Satzbild schließen">✕</button>
      </div>
      <div class="wb-focus-comparison">
        <section class="wb-focus-sentence is-original">
          <div class="wb-focus-label"><span>01</span> Dein Satz</div>
          <p>${renderDiffTokens(originalTokens, changed.original, 'is-changed')}</p>
        </section>
        <div class="wb-focus-transition" aria-hidden="true"><span>↓</span></div>
        <section class="wb-focus-sentence is-corrected">
          <div class="wb-focus-label"><span>02</span> Miras Korrektur</div>
          <p>${renderDiffTokens(correctedTokens, changed.corrected, 'is-improved')}</p>
        </section>
      </div>
      <section class="wb-focus-structure">
        <h4>So hängt der Satz zusammen</h4>
        ${frame ? `
          <div class="wb-clause-map">
            <div class="wb-clause-bridge" aria-hidden="true"></div>
            <div class="wb-clause-parts">
              <div class="wb-clause-endpoint">
                <small>${escapeHtml(frame.leftLabel)}</small>
                <strong>${escapeHtml(frame.left)}</strong>
              </div>
              <div class="wb-clause-middle">
                <small>${escapeHtml(frame.middleLabel)}</small>
                <span>${escapeHtml(frame.middle || '—')}</span>
              </div>
              <div class="wb-clause-endpoint is-final">
                <small>${escapeHtml(frame.rightLabel)}</small>
                <strong>${escapeHtml(frame.right)}</strong>
              </div>
            </div>
            <p class="wb-clause-caption">${escapeHtml(frame.caption)}</p>
          </div>
        ` : `
          <div class="wb-token-flow" aria-label="Wortfolge in Miras Korrektur">
            ${correctedTokens.map((token, index) => `
              <span class="wb-flow-token ${changed.corrected.has(index) ? 'is-improved' : ''}">${escapeHtml(token)}</span>
            `).join('<span class="wb-flow-link" aria-hidden="true">→</span>')}
          </div>
          <p class="wb-focus-hint">Die farbigen Wörter zeigen, was sich geändert hat. Nutze Pfeil, Rahmen oder Stift, um weitere Verbindungen einzuzeichnen.</p>
        `}
      </section>
      ${data.explanation ? `<div class="wb-focus-explanation"><span>💡</span><p><strong>Warum?</strong> ${escapeHtml(data.explanation)}</p></div>` : ''}
    `;
    this.sentenceFocus.hidden = false;
    this.sentenceFocus.querySelector('.wb-focus-close')?.addEventListener('click', () => {
      this.sentenceFocus.hidden = true;
      this.deleteItemBackend(id);
    });
  }

  /* ────────────────────────────────────────────────────────
     7. Smooth Drag & Drop with PointerCapture
     ──────────────────────────────────────────────────────── */
  makeItemDraggable(element, id, onDrop) {
    let startX = 0, startY = 0, origX = 0, origY = 0;
    let isItemDragging = false;

    const onPointerDown = (e) => {
      // Select the item on click
      this.selectItem(id);

      // Allow typing and button clicks without dragging
      if (['INPUT', 'TEXTAREA', 'BUTTON'].includes(e.target.tagName)) return;

      e.stopPropagation();
      isItemDragging = true;
      startX = e.clientX;
      startY = e.clientY;
      origX = parseFloat(element.style.left) || 0;
      origY = parseFloat(element.style.top) || 0;
      element.classList.add('dragging');
      element.setPointerCapture(e.pointerId);

      const onPointerMove = (ev) => {
        if (!isItemDragging) return;
        const dx = (ev.clientX - startX) / this.zoom;
        const dy = (ev.clientY - startY) / this.zoom;

        // Snap to 5px increments for smooth, clean positioning
        const newX = Math.round((origX + dx) / 5) * 5;
        const newY = Math.round((origY + dy) / 5) * 5;

        element.style.left = `${newX}px`;
        element.style.top = `${newY}px`;
      };

      const onPointerUp = (ev) => {
        if (!isItemDragging) return;
        isItemDragging = false;
        element.classList.remove('dragging');
        try {
          element.releasePointerCapture(ev.pointerId);
        } catch (err) {}
        element.removeEventListener('pointermove', onPointerMove);
        element.removeEventListener('pointerup', onPointerUp);
        element.removeEventListener('pointercancel', onPointerUp);

        if (onDrop) {
          onDrop(parseFloat(element.style.left), parseFloat(element.style.top));
        }
      };

      element.addEventListener('pointermove', onPointerMove);
      element.addEventListener('pointerup', onPointerUp);
      element.addEventListener('pointercancel', onPointerUp);
    };

    element.addEventListener('pointerdown', onPointerDown);
  }

  /* ────────────────────────────────────────────────────────
     8. AI Explains While Drawing (Live Teacher Presentation)
     ──────────────────────────────────────────────────────── */
  handleTeacherActions(actions) {
    if (!actions || actions.length === 0) return;

    actions.forEach((act, idx) => {
      setTimeout(() => {
        this.animateTeacherStep(act, idx);
      }, idx * 1200);
    });
  }

  animateTeacherStep(act, stepIndex) {
    // Show Teacher Cursor
    if (this.teacherCursor) {
      this.teacherCursor.style.display = 'flex';
      this.teacherStatus.textContent = '👩‍🏫 Mira zeichnet...';
    }

    // Determine target location (use intelligent staggered coordinates to avoid overlap!)
    let targetX = act.x;
    let targetY = act.y;

    if (act.action === 'create_sentence_bracket') {
      const pos = this.findAvailablePosition('sentence_bracket', 580, 170);
      targetX = pos.x;
      targetY = pos.y;
    } else if (act.action === 'create_sticky') {
      const pos = this.findAvailablePosition('sticky', 230, 190);
      targetX = pos.x;
      targetY = pos.y;
    }

    // Move Teacher Cursor smoothly to target
    if (this.teacherCursor) {
      this.teacherCursor.style.left = `${targetX + 40}px`;
      this.teacherCursor.style.top = `${targetY - 10}px`;
    }

    // Smooth pan viewport to focus on Mira's drawing
    this.smoothPanTo(targetX, targetY);

    setTimeout(() => {
      if (act.action === 'create_sticky') {
        const note = this.createStickyNote({
          id: 'mira-sticky-' + Date.now() + '-' + stepIndex,
          x: targetX,
          y: targetY,
          color: act.color || '#bae6fd',
          title: act.title || 'Grammatik-Regel von Mira',
          text: act.text || '',
          created_by: 'mira'
        }, true);

        note.classList.add('pop-in');

        // Hide pointer after drawing finishes
        setTimeout(() => {
          if (this.teacherCursor) this.teacherCursor.style.display = 'none';
        }, 1200);

      } else if (act.action === 'create_sentence_bracket') {
        const bracketId = 'mira-bracket-' + Date.now() + '-' + stepIndex;
        const bd = act.bracket_data || {};

        const bracket = this.createSentenceBracket({
          id: bracketId,
          x: targetX,
          y: targetY,
          bracket_data: bd,
          created_by: 'mira'
        }, true);

        bracket.classList.add('pop-in');

        // Live Teacher Presentation: Pulse the Verb (Position 2) column to visually emphasize the V2 rule!
        const verbCol = bracket.querySelector('.col-verb');
        if (verbCol) {
          verbCol.classList.add('highlight-pulse');
          if (this.teacherCursor) {
            this.teacherCursor.style.left = `${targetX + 180}px`;
            this.teacherCursor.style.top = `${targetY + 50}px`;
            this.teacherStatus.textContent = '🌟 Verb auf Position 2!';
          }

          setTimeout(() => {
            verbCol.classList.remove('highlight-pulse');
            if (this.teacherCursor) this.teacherCursor.style.display = 'none';
          }, 3500);
        } else {
          setTimeout(() => {
            if (this.teacherCursor) this.teacherCursor.style.display = 'none';
          }, 1500);
        }
      }
    }, 450);
  }

  smoothPanTo(targetX, targetY) {
    const rect = this.viewport.getBoundingClientRect();
    const desiredPanX = rect.width / 2 - targetX * this.zoom - 150;
    const desiredPanY = rect.height / 2 - targetY * this.zoom - 80;

    this.panX = desiredPanX;
    this.panY = desiredPanY;
    this.updateTransform();
  }

  /* ────────────────────────────────────────────────────────
     9. Async Backend Synchronization
     ──────────────────────────────────────────────────────── */
  async loadBoardItems(scenarioId = null) {
    const scId = scenarioId || this.currentScenarioId;
    this.currentScenarioId = scId;

    try {
      const resp = await fetch(`/api/mira/whiteboard?scenario_id=${encodeURIComponent(scId)}`);
      if (!resp.ok) return;
      const items = await resp.json();

      this.itemsLayer.innerHTML = '';
      this.items.clear();
      this.sentenceFocus.hidden = true;
      this.sentenceFocus.innerHTML = '';
      this.drawingStrokes = [];
      this.drawingCtx.clearRect(0, 0, this.drawingCanvas.width, this.drawingCanvas.height);
      this.clearShapePreview();

      // Notes that live calls generated from Mira's own replies are hidden (not
      // deleted): the live Tafel now shows corrections of the learner's sentences.
      const isLiveReplyNote = it => it.created_by === 'mira' && /^mira-(live|pipecat|livekit|bracket)-/.test(it.id);
      items.forEach(it => {
        if (it.item_type === 'sticky') {
          if (isLiveReplyNote(it)) return;
          this.createStickyNote({ id: it.id, ...it.data, created_by: it.created_by }, false);
        } else if (it.item_type === 'sentence_bracket') {
          // Older realtime sessions saved one diagram per assistant sentence.
          // Those auto-parsed cards were not tied to a learner correction and
          // caused the repeated overlap this focused board is replacing.
          if (isLiveReplyNote(it)) return;
          this.createSentenceBracket({ id: it.id, ...it.data, created_by: it.created_by }, false);
        } else if (it.item_type === 'sentence_correction') {
          this.renderSentenceFocus(it.id, it.data);
        } else if (it.item_type === 'learner_correction') {
          this.drawLearnerCorrection({ ...it.data, id: it.id }, { animate: false });
        } else if (it.item_type === 'drawing_path') {
          if (it.data && it.data.strokes) {
            this.drawingStrokes = it.data.strokes;
            this.redrawAllStrokes();
          }
        }
      });
    } catch (err) {
      console.warn('Could not load whiteboard items:', err);
    }
  }

  async saveItemBackend(id, itemType, data) {
    try {
      await fetch('/api/mira/whiteboard/item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: id,
          item_type: itemType,
          scenario_id: this.currentScenarioId,
          data: data,
          created_by: data.created_by || 'student'
        })
      });
    } catch (err) {
      console.warn('Failed to save whiteboard item:', err);
    }
  }

  async deleteItemBackend(id) {
    try {
      await fetch(`/api/mira/whiteboard/item/${encodeURIComponent(id)}`, { method: 'DELETE' });
    } catch (err) {
      console.warn('Failed to delete whiteboard item:', err);
    }
  }

  async clearBoard() {
    this.itemsLayer.innerHTML = '';
    this.items.clear();
    this.sentenceFocus.hidden = true;
    this.sentenceFocus.innerHTML = '';
    this.selectedItemId = null;
    this.drawingStrokes = [];
    this.drawingCtx.clearRect(0, 0, this.drawingCanvas.width, this.drawingCanvas.height);
    try {
      await fetch(`/api/mira/whiteboard/clear?scenario_id=${encodeURIComponent(this.currentScenarioId)}`, { method: 'DELETE' });
    } catch (err) {
      console.warn('Failed to clear whiteboard:', err);
    }
  }

  async saveDrawingLayer() {
    try {
      await fetch('/api/mira/whiteboard/item', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: `drawings-${this.currentScenarioId}`,
          item_type: 'drawing_path',
          scenario_id: this.currentScenarioId,
          data: { strokes: this.drawingStrokes },
          created_by: 'student'
        })
      });
    } catch (err) {
      console.warn('Failed to save drawings:', err);
    }
  }

  triggerAskMira(itemId, content) {
    const event = new CustomEvent('mira:ask-whiteboard', {
      detail: { itemId, content, scenarioId: this.currentScenarioId }
    });
    window.dispatchEvent(event);
  }
}

function splitSentenceTokens(sentence) {
  return String(sentence || '').trim().split(/\s+/).filter(Boolean);
}

function normalizeSentenceToken(token) {
  return String(token || '').replace(/^["'„“”([{]+|["'„“”.,!?;:)}\]]+$/g, '').toLocaleLowerCase('de-DE');
}

function findChangedSentenceTokens(originalTokens, correctedTokens) {
  const left = originalTokens.map(normalizeSentenceToken);
  const right = correctedTokens.map(normalizeSentenceToken);
  let prefixLength = 0;
  while (
    prefixLength < left.length &&
    prefixLength < right.length &&
    left[prefixLength] && left[prefixLength] === right[prefixLength]
  ) prefixLength++;

  let suffixLength = 0;
  while (
    suffixLength < left.length - prefixLength &&
    suffixLength < right.length - prefixLength &&
    left[left.length - 1 - suffixLength] &&
    left[left.length - 1 - suffixLength] === right[right.length - 1 - suffixLength]
  ) suffixLength++;

  return {
    original: new Set(originalTokens.map((_, index) => index).filter(
      index => index >= prefixLength && index < left.length - suffixLength
    )),
    corrected: new Set(correctedTokens.map((_, index) => index).filter(
      index => index >= prefixLength && index < right.length - suffixLength
    ))
  };
}

function renderDiffTokens(tokens, changedTokens, className) {
  if (!tokens.length) return '<span class="wb-focus-empty">Kein Satz übermittelt</span>';
  return tokens.map((token, index) => `
    <span class="wb-diff-token ${changedTokens.has(index) ? className : ''}">${escapeHtml(token)}</span>
  `).join(' ');
}

function identifyVerbFrame(sentence) {
  const tokens = splitSentenceTokens(sentence);
  const clean = tokens.map(token => normalizeSentenceToken(token));
  const last = clean.at(-1) || '';
  const modalVerbs = new Set([
    'kann', 'kannst', 'können', 'könnt', 'konnte', 'konnten',
    'muss', 'musst', 'müssen', 'müsst', 'musste', 'mussten',
    'will', 'willst', 'wollen', 'wollt', 'wollte', 'wollten',
    'soll', 'sollst', 'sollen', 'sollt', 'sollte', 'sollten',
    'darf', 'darfst', 'dürfen', 'dürft', 'durfte', 'durften',
    'mag', 'mögen', 'möchte', 'möchtest', 'möchten', 'möchtet'
  ]);
  const auxiliaries = new Set([
    'habe', 'hast', 'hat', 'haben', 'habt', 'hatte', 'hatten',
    'bin', 'bist', 'ist', 'sind', 'seid', 'war', 'waren'
  ]);
  const subordinateMarkers = new Set(['weil', 'dass', 'wenn', 'obwohl', 'damit', 'nachdem', 'bevor']);
  const irregularPrefixedParticiples = new Set([
    'besucht', 'bestellt', 'bezahlt', 'benutzt', 'bekommen', 'erklärt', 'erzählt',
    'erledigt', 'erfahren', 'verkauft', 'verdient', 'verstanden', 'verloren',
    'verbracht', 'versucht', 'entschieden', 'empfohlen', 'erlaubt'
  ]);

  if (tokens.length >= 3 && subordinateMarkers.has(clean[0])) {
    return {
      leftLabel: 'Nebensatz-Einleitung',
      left: tokens[0],
      middleLabel: 'Satzinhalt',
      middle: tokens.slice(1, -1).join(' '),
      rightLabel: 'Finites Verb am Ende',
      right: tokens.at(-1),
      caption: 'Die Einleitung öffnet den Nebensatz; das finite Verb steht am Schluss.'
    };
  }

  const modalIndex = clean.findIndex((word, index) => modalVerbs.has(word) && index < clean.length - 1);
  if (
    modalIndex >= 0 &&
    tokens.length >= modalIndex + 2 &&
    /(?:en|sein|tun)[.!?;:]?$/.test(last)
  ) {
    const right = clean.at(-2) === 'zu' ? tokens.slice(-2).join(' ') : tokens.at(-1);
    const middleEnd = clean.at(-2) === 'zu' ? -2 : -1;
    return {
      leftLabel: 'Modalverb · Klammer auf',
      left: tokens[modalIndex],
      middleLabel: 'Mittelfeld',
      middle: tokens.slice(modalIndex + 1, middleEnd).join(' '),
      rightLabel: 'Infinitiv · Klammer zu',
      right,
      caption: 'Das finite Modalverb steht früh; der Infinitiv schließt die Verbklammer am Satzende.'
    };
  }

  const auxiliaryIndex = clean.findIndex((word, index) => auxiliaries.has(word) && index < clean.length - 1);
  const hasParticipleEnding =
    /^(?:ge\w+|[a-zäöüß]+ge\w+)(?:t|en)$/i.test(last) ||
    /iert$/i.test(last) ||
    irregularPrefixedParticiples.has(last);
  if (
    auxiliaryIndex >= 0 &&
    tokens.length >= auxiliaryIndex + 2 &&
    hasParticipleEnding
  ) {
    return {
      leftLabel: 'Hilfsverb · Klammer auf',
      left: tokens[auxiliaryIndex],
      middleLabel: 'Mittelfeld',
      middle: tokens.slice(auxiliaryIndex + 1, -1).join(' '),
      rightLabel: 'Partizip II · Klammer zu',
      right: tokens.at(-1),
      caption: 'Das finite Hilfsverb steht links; das Partizip II schließt die Verbklammer.'
    };
  }

  const separablePrefixes = new Set(['ab', 'an', 'auf', 'aus', 'ein', 'mit', 'nach', 'vor', 'zu', 'zurück', 'zusammen', 'vorbei']);
  if (tokens.length >= 4 && separablePrefixes.has(last.replace(/[.!?;:]$/, ''))) {
    return {
      leftLabel: 'Finites Verb · Klammer auf',
      left: tokens[1],
      middleLabel: 'Mittelfeld',
      middle: tokens.slice(2, -1).join(' '),
      rightLabel: 'Trennbares Präfix · Klammer zu',
      right: tokens.at(-1),
      caption: 'Bei diesem trennbaren Verb steht das Präfix am Satzende.'
    };
  }

  return null;
}

const LEARNER_ERROR_LABELS = {
  verb_form: 'Verbform',
  spelling: 'Schreibung',
  word_order: 'Wortstellung',
  case: 'Kasus',
  gender: 'Artikel',
  preposition: 'Präposition',
  vocabulary: 'Wortwahl',
  adjective_ending: 'Adjektivendung',
  plural: 'Plural',
  auxiliary: 'Hilfsverb',
  separable_verb: 'Trennbares Verb',
  negation: 'Verneinung',
  clause_structure: 'Satzbau',
  other: 'Grammatik'
};

/** Token index range [start, end) where fragment's words appear in tokens. */
function locateFragment(tokens, fragment, taken = new Set()) {
  const needle = splitSentenceTokens(fragment).map(normalizeSentenceToken);
  if (!needle.length) return null;
  const words = tokens.map(normalizeSentenceToken);
  for (let start = 0; start + needle.length <= words.length; start++) {
    const range = needle.map((_, offset) => start + offset);
    if (range.some(index => taken.has(index))) continue;
    if (needle.every((word, offset) => words[start + offset] === word)) {
      return { start, end: start + needle.length };
    }
  }
  return null;
}

function buildLearnerCorrectionMarkup(data) {
  const said = splitSentenceTokens(data.original);
  const right = splitSentenceTokens(data.corrected);
  const fixes = data.fixes || [];

  // Red-pen spans on the learner sentence, numbered in the order Mira explains them.
  const saidMarks = new Map();
  const taken = new Set();
  fixes.forEach((fix, index) => {
    const span = locateFragment(said, fix.wrong, taken);
    if (span) {
      for (let i = span.start; i < span.end; i++) taken.add(i);
      saidMarks.set(span.start, { ...span, fix, index, numbers: [index + 1] });
      return;
    }
    // A phrase that breaks two rules is struck once and carries both numbers.
    const overlap = locateFragment(said, fix.wrong);
    if (!overlap) return;
    const owner = [...saidMarks.values()].find(m => overlap.start < m.end && overlap.end > m.start);
    owner?.numbers.push(index + 1);
  });

  // Highlighter on the corrected sentence: the fixes' replacements, else a diff.
  const highlighted = new Set();
  const rightTaken = new Set();
  fixes.forEach(fix => {
    const span = locateFragment(right, fix.right, rightTaken);
    if (!span) return;
    for (let i = span.start; i < span.end; i++) { highlighted.add(i); rightTaken.add(i); }
  });
  if (!highlighted.size) {
    findChangedSentenceTokens(said, right).corrected.forEach(index => highlighted.add(index));
  }

  const saidHtml = [];
  for (let i = 0; i < said.length; i++) {
    const mark = saidMarks.get(i);
    if (!mark) {
      saidHtml.push(`<span class="lc-token">${escapeHtml(said[i])}</span>`);
      continue;
    }
    const delay = (mark.index * 1.1).toFixed(1);
    const wrongText = said.slice(mark.start, mark.end).join(' ');
    // Long rewrites would overflow as handwriting; strike them inline (wraps with
    // the text) and let the highlighted sentence and the note show the fix.
    if (mark.end - mark.start > 3 || [...String(mark.fix.right)].length > 24) {
      saidHtml.push(`<span class="lc-wrong-long" style="--lc-delay:${delay}s">${escapeHtml(wrongText)}</span><sup class="lc-num lc-num-inline" style="--lc-delay:${delay}s">${mark.numbers.join('·')}</sup>`);
      i = mark.end - 1;
      continue;
    }
    saidHtml.push(`
      <span class="lc-wrong" style="--lc-delay:${delay}s; min-width:calc(${[...String(mark.fix.right)].length}ch * 0.8 + 0.3rem)">
        <span class="lc-word">${escapeHtml(wrongText)}<svg class="lc-strike" viewBox="0 0 100 20" preserveAspectRatio="none" aria-hidden="true"><path d="M2 13 C 22 8, 40 15, 60 10 S 88 8, 98 11" /></svg><sup class="lc-num">${mark.numbers.join('·')}</sup></span>
        <span class="lc-handwrite">${escapeHtml(mark.fix.right)}</span>
      </span>`);
    i = mark.end - 1;
  }

  const highlightDelay = (Math.max(1, fixes.length) * 1.1).toFixed(1);
  const rightHtml = right.map((token, index) => highlighted.has(index)
    ? `<mark class="lc-hl" style="--lc-delay:${highlightDelay}s">${escapeHtml(token)}</mark>`
    : `<span class="lc-token">${escapeHtml(token)}</span>`).join(' ');

  const notes = fixes.map((fix, index) => `
    <li style="--lc-delay:${(Number(highlightDelay) + 0.5 + index * 0.25).toFixed(2)}s">
      <span class="lc-note-num">${index + 1}</span>
      <div>
        <strong><s>${escapeHtml(fix.wrong)}</s> → ${escapeHtml(fix.right)}</strong>
        <span class="lc-cat">${escapeHtml(LEARNER_ERROR_LABELS[fix.category] || 'Grammatik')}</span>
        <p>${escapeHtml(fix.explanation)}</p>
        ${fix.rule ? `
          <div class="lc-rule">
            <span class="lc-rule-name">📘 Regel${fix.rule_name ? ` · ${escapeHtml(fix.rule_name)}` : ''}</span>
            <p>${escapeHtml(fix.rule)}</p>
            ${fix.example ? `<p class="lc-example"><span aria-hidden="true">✓</span> ${escapeHtml(fix.example)}</p>` : ''}
          </div>` : ''}
      </div>
    </li>`).join('');
  const structure = data.sentence_structure ? `
    <div class="lc-structure" style="--lc-delay:${(Number(highlightDelay) + 0.3).toFixed(2)}s">
      <span class="lc-rule-name">🧩 Satzbau</span>
      <p>${escapeHtml(data.sentence_structure)}</p>
    </div>` : '';
  const ruleCount = fixes.length;
  const ruleNames = new Set(fixes.map(fix => fix.rule_name || fix.category)).size;

  return `
    <div class="wb-item-header lc-header">
      <span class="wb-author-badge mira">✏️ Mira korrigiert</span>
      ${ruleCount ? `<span class="lc-count">${ruleCount} Fehler · ${ruleNames === 1 ? '1 Regel' : `${ruleNames} Regeln`}</span>` : ''}
      <button class="wb-item-btn wb-btn-delete" title="Korrektur entfernen" aria-label="Korrektur entfernen">✕</button>
    </div>
    <div class="lc-row">
      <span class="lc-label">Du hast gesagt</span>
      <p class="lc-sentence lc-said">${saidHtml.join(' ')}</p>
    </div>
    <div class="lc-row">
      <span class="lc-label">So ist es richtig</span>
      <p class="lc-sentence lc-right">${rightHtml}</p>
    </div>
    ${structure}
    ${notes ? `<ol class="lc-notes">${notes}</ol>` : ''}
  `;
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

window.MiraWhiteboard = MiraWhiteboard;
