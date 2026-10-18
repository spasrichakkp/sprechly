/* Freehand pen, highlighter, eraser and shapes with smoothed strokes and undo. */

export const boardDrawing = {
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
  },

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
  },

  drawShapePreview(start, end) {
    this.clearShapePreview();
    const previousContext = this.drawingCtx;
    this.drawingCtx = this.previewCtx;
    this.drawSegment(start, end);
    this.drawingCtx = previousContext;
  },

  clearShapePreview() {
    this.previewCtx?.clearRect(0, 0, this.previewCanvas.width, this.previewCanvas.height);
  },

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
  },

  undoStroke() {
    if (this.drawingStrokes.length > 0) {
      this.strokeUndoStack.push(this.drawingStrokes.pop());
      this.redrawAllStrokes();
      this.saveDrawingLayer();
    }
  },
};
