/* The toolbar, its buttons and the keyboard shortcuts (V, H, N, S, P, M, E, ⌘Z). */

export const boardTools = {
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
      if (confirm('Die Tafel dieser Sitzung leeren? Dein Fehlernotizbuch und deine Lernkarten bleiben.')) {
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
  },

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
  },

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
  },
};
