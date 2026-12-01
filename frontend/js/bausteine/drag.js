/* Dragging a brick with mouse, finger or pen. A press without movement stays an ordinary click,
   so every brick also works by picking it and then its place. */

const START_DISTANCE = 6; // px before a press counts as dragging

/** ``host`` holds the dragged copy (the design tokens are scoped to the tab); ``onDrop`` gets
    the element under the pointer. */
export function draggable(node, { host, onDrop }) {
  node.classList.add('bst-draggable');
  node.addEventListener('pointerdown', start => {
    if (start.button !== 0) return;
    let ghost = null;
    const under = event => document.elementFromPoint(event.clientX, event.clientY);
    let over = null;
    const mark = target => {
      over?.classList.remove('bst-over');
      over = target;
      over?.classList.add('bst-over');
    };
    const move = event => {
      if (!ghost) {
        if (Math.hypot(event.clientX - start.clientX, event.clientY - start.clientY) < START_DISTANCE) return;
        const box = node.getBoundingClientRect();
        ghost = node.cloneNode(true);
        ghost.classList.add('bst-ghost');
        ghost.setAttribute('aria-hidden', 'true');
        ghost.grip = { x: start.clientX - box.left, y: start.clientY - box.top };
        host.append(ghost);
        node.classList.add('bst-lifted');
      }
      ghost.style.left = `${event.clientX - ghost.grip.x}px`;
      ghost.style.top = `${event.clientY - ghost.grip.y}px`;
      mark(under(event)?.closest('[data-drop]') || null);
    };
    const end = event => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', end);
      window.removeEventListener('pointercancel', end);
      if (!ghost) return;
      ghost.remove();
      mark(null);
      node.classList.remove('bst-lifted');
      // The click that follows a drag is not a pick.
      const swallow = click => { click.stopPropagation(); click.preventDefault(); };
      window.addEventListener('click', swallow, true);
      setTimeout(() => window.removeEventListener('click', swallow, true), 0);
      if (event.type === 'pointerup') onDrop(under(event)?.closest('[data-drop]') || null);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  });
}
