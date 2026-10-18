/* Shared behaviour of the public pages (home, about, FAQ): header, theme,
   scroll reveals, the invite dialog and the "Open app" switch for logged-in visitors. */

const THEME_KEY = 'sprechly_theme';

/** Link that opens the registration form with the invite code filled in. */
export function inviteHref(code) {
  const clean = String(code || '').trim().toUpperCase().replace(/\s+/g, '');
  return clean ? `/login?invite=${encodeURIComponent(clean)}` : '/login?register';
}

function currentTheme(doc, win) {
  const chosen = doc.documentElement.dataset.theme;
  if (chosen === 'light' || chosen === 'dark') return chosen;
  return win.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}

function setupTheme(doc, win) {
  doc.querySelectorAll('[data-theme-toggle]').forEach(button => {
    button.addEventListener('click', () => {
      const next = currentTheme(doc, win) === 'dark' ? 'light' : 'dark';
      doc.documentElement.dataset.theme = next;
      try { win.localStorage.setItem(THEME_KEY, next); } catch (_) { /* storage blocked */ }
    });
  });
}

function setupHeader(doc, win) {
  const header = doc.querySelector('.site-header');
  const onScroll = () => header?.classList.toggle('scrolled', win.scrollY > 8);
  win.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  const toggle = doc.querySelector('.nav-toggle');
  const nav = doc.getElementById('site-nav');
  toggle?.addEventListener('click', () => {
    const open = !nav.classList.contains('open');
    nav.classList.toggle('open', open);
    toggle.setAttribute('aria-expanded', String(open));
  });
  nav?.addEventListener('click', event => {
    if (event.target.closest('a')) {
      nav.classList.remove('open');
      toggle?.setAttribute('aria-expanded', 'false');
    }
  });
}

function setupReveal(doc, win) {
  const items = doc.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in win) || win.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    items.forEach(item => item.classList.add('in'));
    return;
  }
  const observer = new win.IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add('in');
      observer.unobserve(entry.target);
    });
  }, { threshold: 0.18, rootMargin: '0px 0px -40px 0px' });
  items.forEach(item => observer.observe(item));
}

const TICKET_HTML = `
  <div class="ticket">
    <div class="ticket-main">
      <small>Einladung · Admit one</small>
      <h3>Your seat at Mira's table</h3>
      <form class="ticket-form" data-invite-form>
        <label class="sr-only" for="dialog-invite-code">Invite code</label>
        <input id="dialog-invite-code" name="code" placeholder="ABCD-EFGH-JKMN" autocomplete="off" autocapitalize="characters" spellcheck="false">
        <button type="submit">Redeem</button>
      </form>
    </div>
    <div class="ticket-stub" aria-hidden="true">Sprechly</div>
  </div>`;

function buildDialog(doc) {
  const dialog = doc.createElement('dialog');
  dialog.className = 'invite-dialog';
  dialog.setAttribute('aria-labelledby', 'invite-dialog-title');
  dialog.innerHTML = `
    <div class="inner">
      <button class="icon-btn close" type="button" aria-label="Close" data-close>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>
      </button>
      <span class="eyebrow">Invite-only</span>
      <h2 id="invite-dialog-title">Sorry, the door is invite-only. 🔒</h2>
      <p>We keep Sprechly small so every learner gets a fast, patient Mira. New seats open through people who already learn with us.</p>
      ${TICKET_HTML}
      <ul class="invite-steps">
        <li><b>1</b><span>Ask a friend, classmate or teacher who already learns with Sprechly to get you a code.</span></li>
        <li><b>2</b><span>Open the invite link (or paste the code above) and pick a username.</span></li>
        <li><b>3</b><span>Say <em>„Hallo, Mira!"</em>. That's it.</span></li>
      </ul>
    </div>`;
  doc.body.append(dialog);
  dialog.addEventListener('click', event => {
    if (event.target === dialog || event.target.closest('[data-close]')) dialog.close();
  });
  return dialog;
}

function setupInvites(doc, win) {
  let dialog = null;
  doc.addEventListener('click', event => {
    const opener = event.target.closest('[data-invite-open]');
    if (!opener) return;
    event.preventDefault();
    dialog ||= buildDialog(doc);
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else win.location.assign(inviteHref(''));
  });
  doc.addEventListener('submit', event => {
    const form = event.target.closest('[data-invite-form]');
    if (!form) return;
    event.preventDefault();
    const input = form.querySelector('input');
    if (!input.value.trim()) {
      input.focus();
      return;
    }
    win.location.assign(inviteHref(input.value));
  });
}

/** A logged-in visitor gets "Open app" instead of "Log in" / "Get invited". */
async function setupAccountLinks(doc, win) {
  try {
    const response = await win.fetch('/api/auth/me', { credentials: 'same-origin' });
    if (!response.ok) return;
    doc.querySelectorAll('[data-auth-link]').forEach(link => {
      link.textContent = 'Open app';
      link.href = '/';
      link.removeAttribute('data-invite-open');
    });
  } catch (_) { /* offline: keep the public links */ }
}

export function initSite(doc = document, win = window) {
  setupTheme(doc, win);
  setupHeader(doc, win);
  setupReveal(doc, win);
  setupInvites(doc, win);
  setupAccountLinks(doc, win);
  const year = doc.getElementById('year');
  if (year) year.textContent = String(new Date().getFullYear());
}

if (typeof document !== 'undefined') initSite();
