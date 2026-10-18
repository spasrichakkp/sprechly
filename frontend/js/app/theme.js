/* Light and dark theme: the stored preference, the system setting and the controls. */

export const theme = {
  // "system" follows the operating system; "light"/"dark" are fixed. A per-browser
  // display preference, so it lives in localStorage (index.html applies it before
  // the styles load).
  themePreference() {
    try {
      const stored = localStorage.getItem('sprechly_theme');
      return stored === 'light' || stored === 'dark' ? stored : 'system';
    } catch (_) {
      return 'system';
    }
  },

  effectiveTheme() {
    const fixed = document.documentElement.dataset.theme;
    if (fixed === 'light' || fixed === 'dark') return fixed;
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  },

  applyTheme(preference) {
    const root = document.documentElement;
    if (preference === 'light' || preference === 'dark') root.dataset.theme = preference;
    else delete root.dataset.theme;
    try {
      if (preference === 'light' || preference === 'dark') localStorage.setItem('sprechly_theme', preference);
      else localStorage.removeItem('sprechly_theme');
    } catch (_) { /* storage blocked: the choice lasts for this page only */ }
    this.renderThemeControls();
  },

  renderThemeControls() {
    const dark = this.effectiveTheme() === 'dark';
    const toggle = document.getElementById('btn-theme-toggle');
    if (toggle) {
      const label = dark ? 'Helles Design einschalten' : 'Dunkles Design einschalten';
      toggle.setAttribute('aria-label', label);
      toggle.title = label;
      toggle.setAttribute('aria-pressed', String(dark));
    }
    const select = document.getElementById('prof-theme');
    if (select) select.value = this.themePreference();
  },

  bindThemeEvents() {
    document.getElementById('btn-theme-toggle')?.addEventListener('click', () => {
      this.applyTheme(this.effectiveTheme() === 'dark' ? 'light' : 'dark');
    });
    document.getElementById('prof-theme')?.addEventListener('change', event => {
      this.applyTheme(event.target.value);
    });
    window.matchMedia?.('(prefers-color-scheme: dark)').addEventListener?.('change', () => this.renderThemeControls());
    this.renderThemeControls();
  },
};
