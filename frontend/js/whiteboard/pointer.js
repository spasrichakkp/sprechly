/* Pointer input: panning, zooming, selecting and dragging cards. */

export const boardPointer = {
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
  },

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
  },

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
  },

  clientToSurfaceCoords(clientX, clientY) {
    const rect = this.viewport.getBoundingClientRect();
    return {
      x: (clientX - rect.left - this.panX) / this.zoom,
      y: (clientY - rect.top - this.panY) / this.zoom
    };
  },

  getViewportCenter() {
    const rect = this.viewport.getBoundingClientRect();
    const cx = (rect.width / 2 - this.panX) / this.zoom;
    const cy = (rect.height / 2 - this.panY) / this.zoom;
    return { x: cx, y: cy };
  },

  setZoom(val) {
    this.zoom = Math.min(Math.max(0.3, val), 2.5);
    this.updateTransform();
  },

  isShapeTool(tool) {
    return ['arrow', 'rectangle', 'ellipse'].includes(tool);
  },

  isDrawingTool(tool) {
    return this.isShapeTool(tool) || ['pen', 'highlighter', 'eraser'].includes(tool);
  },

  updateTransform() {
    this.surface.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.zoom})`;
    const zoomLabel = this.container.querySelector('#wb-zoom-val');
    if (zoomLabel) {
      zoomLabel.textContent = Math.round(this.zoom * 100) + '%';
    }
  },

  deselectAllItems() {
    this.itemsLayer.querySelectorAll('.wb-item').forEach(el => el.classList.remove('selected'));
    this.selectedItemId = null;
  },

  selectItem(id) {
    this.deselectAllItems();
    this.selectedItemId = id;
    const el = document.getElementById(id);
    if (el) {
      el.classList.add('selected');
      // Bring to front
      this.itemsLayer.appendChild(el);
    }
  },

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
  },
};
