/* Small DOM builders for the Bausteine tab. The design system's components return elements,
   so the tab builds elements too; text always goes through textContent. */

/** h('p', { class: 'bst-note' }, 'text', childElement). Falsy attributes and children are skipped. */
export function h(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === null || value === undefined || value === false) continue;
    if (name === 'class') node.className = value;
    else if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? '' : value);
  }
  node.append(...children.flat().filter(child => child !== null && child !== undefined && child !== false));
  return node;
}

export function button(label, onclick, { primary = false, ...attributes } = {}) {
  return h('button', { type: 'button', class: `bs-btn${primary ? ' bs-btn-primary' : ''}`, onclick, ...attributes }, label);
}

/** German learning material inside the English interface. */
export const german = (text, attributes = {}) => h('span', { lang: 'de', ...attributes }, text);

/** The system's only motion: a brick that changes state or lands clicks into place. */
export function snap(node) {
  node.classList.add('bs-snap');
  return node;
}
