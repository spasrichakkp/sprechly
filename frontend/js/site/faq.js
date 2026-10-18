/* FAQ page: search box and topic chips filter the questions. */

/** True when a question of `category` with `text` passes the topic and search filters. */
export function matchesFaq(text, category, query, topic) {
  if (topic !== 'all' && category !== topic) return false;
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const haystack = text.toLowerCase();
  return words.every(word => haystack.includes(word));
}

export function mountFaq(doc) {
  const input = doc.getElementById('faq-query');
  const items = [...doc.querySelectorAll('[data-faq-list] .faq-item')];
  const empty = doc.querySelector('[data-faq-empty]');
  const chips = [...doc.querySelectorAll('.faq-cats [data-cat]')];
  let topic = 'all';

  const apply = () => {
    const query = input.value.trim();
    let shown = 0;
    items.forEach(item => {
      const visible = matchesFaq(item.textContent, item.dataset.cat, query, topic);
      item.hidden = !visible;
      if (visible) shown += 1;
      if (query && visible) item.open = true;
    });
    empty.hidden = shown > 0;
  };

  input.addEventListener('input', apply);
  chips.forEach(chip => chip.addEventListener('click', () => {
    topic = chip.dataset.cat;
    chips.forEach(other => other.setAttribute('aria-pressed', String(other === chip)));
    apply();
  }));
}

if (typeof document !== 'undefined' && document.querySelector('[data-faq-list]')) mountFaq(document);
